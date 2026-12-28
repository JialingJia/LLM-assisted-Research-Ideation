import os
import re
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Tuple, Optional
from langchain_core.documents import Document
from .keyword_store import KeywordStore
from ddgs import DDGS
from utils.logging import log_rag_operation
from utils.preprocess import sanitize_text
from utils.publications import arxiv_id, find_publications, is_published_venue

# So that two requests don't build the index at once
build_lock = threading.Lock()

def load_processed_chunks(processed_dir="../processed_chunks"):
    """Load all processed chunks from the processed directory."""
    all_documents = []
    
    if not os.path.exists(processed_dir):
        print(f"❌ Processed directory not found: {processed_dir}")
        return all_documents
        
    # Find all JSON files in the directory
    json_files = [f for f in os.listdir(processed_dir) if f.endswith("_chunks.json")]
    
    print(f"🔍 Loading chunks from {len(json_files)} files...")
    
    def load(json_file):
        try:
            with open(os.path.join(processed_dir, json_file), 'r', encoding='utf-8') as f:
                return [Document(page_content=chunk["page_content"], metadata=chunk["metadata"]) for chunk in json.load(f)]
        except Exception as e:
            print(f"❌ Error loading chunks from {json_file}: {e}")
            return []
    
    # Several at once, as each file is a separate request when the library is in a storage bucket
    with ThreadPoolExecutor(16) as pool:
        for documents in pool.map(load, json_files):
            all_documents.extend(documents)
    
    print(f"📚 Total chunks loaded: {len(all_documents)}")
    return all_documents

def generate_citation_id(metadata: Dict) -> str:
    """
    Generate a citation-based ID using the format: {FirstAuthorLastName}{Year}{First3TitleWords}
    
    Args:
        metadata: Document metadata containing author, year, and title information
        
    Returns:
        str: A unique citation-based ID
    """
    # Extract required components
    authors = metadata.get('authors', '')
    year = metadata.get('year', '')
    title = metadata.get('title', '')
    
    # Process first author's last name
    if authors:
        # Handle multiple authors (split by commas or 'and')
        author_list = re.split(r',|\sand\s', authors)
        first_author = author_list[0].strip()
        
        # Extract last name - assume last word is the last name
        name_parts = first_author.split()
        last_name = name_parts[-1] if name_parts else 'Unknown'
    else:
        last_name = 'Unknown'
    
    # Process year
    year_str = str(year) if year else 'XXXX'
    
    # Process first three title words
    if title:
        # Remove special characters and split into words
        clean_title = re.sub(r'[^\w\s]', '', title)
        title_words = clean_title.split()
        
        # Get up to first three words and capitalize them
        first_three_words = title_words[:3]
        capitalized_words = [word.capitalize() for word in first_three_words]
        title_part = ''.join(capitalized_words)
    else:
        title_part = 'UntitledDocument'
    
    # Combine to create the citation ID
    citation_id = f"{last_name}{year_str}{title_part}"
    
    # Normalize ID - remove any remaining special characters and spaces
    normalized_id = re.sub(r'[^\w]', '', citation_id)
    
    return normalized_id

def load_vector_store(vector_store_dir):
    """
    Open the keyword index of the paper library, building it from the chunk files
    (new_chunks, next to vector_store_dir) the first time.
    
    Returns:
        The store, or None if it could not be opened
    """
    try:
        os.makedirs(vector_store_dir, exist_ok=True)
        store = KeywordStore(os.path.join(vector_store_dir, "keyword_index.sqlite3"))
        with build_lock:
            if not store.count():
                data_dir = os.environ.get("DATA_DIR") or os.path.dirname(os.path.abspath(vector_store_dir))
                chunks_dir = os.path.join(data_dir, "new_chunks")
                update_vector_store(store, load_processed_chunks(chunks_dir))
        return store
    except Exception as e:
        print(f"❌ Error opening the library: {str(e)}")
        return None
    
def update_vector_store(vector_store, new_chunks):
    """
    Add chunks to an existing vector store, skipping reference sections and chunks it already has.
    
    Args:
        vector_store: Existing vector store to update
        new_chunks: Documents to add
        
    Returns:
        Updated vector store
    """
    # Filter out reference sections
    non_reference_chunks = [chunk for chunk in new_chunks 
                          if not chunk.metadata.get('is_reference_section', False)]
    
    print(f"🧹 Filtered out {len(new_chunks) - len(non_reference_chunks)} reference chunks")
    print(f"✅ Proceeding with {len(non_reference_chunks)} non-reference chunks")
    
    try:
        # Get existing chunks to detect duplicates
        existing_docs = vector_store.get()
        existing_contents = set()
        
        # Create a set of existing content hashes
        if existing_docs["documents"]:
            for content in existing_docs["documents"]:
                existing_contents.add(hash(content))
            
            print(f"ℹ️ Found {len(existing_contents)} existing chunks in vector store")
        
        # Filter out duplicates
        unique_chunks = []
        duplicate_count = 0
        
        for chunk in non_reference_chunks:
            chunk.page_content = sanitize_text(chunk.page_content)
            content_hash = hash(chunk.page_content)
            if content_hash not in existing_contents:
                unique_chunks.append(chunk)
                # Add to existing set to prevent duplicates within this batch too
                existing_contents.add(content_hash)
            else:
                duplicate_count += 1
        
        print(f"🔍 Filtered out {duplicate_count} duplicate chunks")
        print(f"✅ Adding {len(unique_chunks)} unique new chunks to vector store")
        
        # If no unique chunks found, return early
        if not unique_chunks:
            print("ℹ️ No new unique chunks to add. Vector store unchanged.")
            return vector_store
            
        # Generate citation IDs for each unique chunk
        id_counts = {}  # Track duplicate IDs to handle collisions
        
        print("🔖 Generating citation IDs for new chunks...")
        for chunk in unique_chunks:
            # Generate base citation ID
            base_id = generate_citation_id(chunk.metadata)
            
            # Handle potential collisions by adding a suffix
            if base_id in id_counts:
                id_counts[base_id] += 1
                citation_id = f"{base_id}_{id_counts[base_id]}"
            else:
                id_counts[base_id] = 0
                citation_id = base_id
            
            # Add citation ID to metadata
            chunk.metadata['citation_id'] = citation_id
        
        for chunk in unique_chunks:
            chunk.metadata = {key: sanitize_text(value) for key, value in chunk.metadata.items() if value is not None}
        vector_store.add_documents(unique_chunks)
        log_rag_operation(f"✅ Added {len(unique_chunks)} new chunks to the library")
        
        return vector_store
        
    except Exception as e:
        print(f"❌ Error updating vector store: {e}")
        raise
            
# Most passages taken from the selected papers (about 400 tokens each), so that they fit in a prompt
MAX_SELECTED_CHUNKS = 60

def limit_selected_chunks(vector_store, query, where, found, limit=MAX_SELECTED_CHUNKS):
    """
    Keep the passages of the selected papers that best match the query, taking
    turns between papers so that a long one doesn't crowd out the others.
    Every paper keeps at least one. Returns (text, metadata) pairs, best first.
    """
    pairs = list(zip(found["documents"], found["metadatas"]))
    if len(pairs) <= limit:
        return pairs
    
    by_paper = {}
    ranked = [(doc.page_content, doc.metadata) for doc in vector_store.search(query, k=len(pairs), where=where)]
    # Passages sharing no words with the query go last, so their paper is still represented
    matched = {text for text, _ in ranked}
    ranked += [pair for pair in pairs if pair[0] not in matched]
    for text, metadata in ranked:
        paper = metadata.get('title') or metadata.get('source')
        by_paper.setdefault(paper, []).append((text, metadata))
    
    limit = max(limit, len(by_paper))
    kept = []
    turn = 0
    while len(kept) < limit and any(turn < len(passages) for passages in by_paper.values()):
        kept += [passages[turn] for passages in by_paper.values() if turn < len(passages)]
        turn += 1
    return kept[:limit]

def format_reference(metadata: Dict, publication: Optional[Dict[str, str]] = None) -> str:
    """Reference text for a paper, naming the journal or conference rather than arXiv if it is known."""
    publication = publication or {}
    venue = metadata.get('venue') or ''
    if not is_published_venue(venue):
        venue = publication.get('venue') or ('arXiv preprint' if arxiv_id(metadata.get('url')) else '')
    
    reference = f"{metadata.get('authors', 'Unknown Authors')} ({metadata.get('year', '')}). {metadata.get('title', 'Unknown Title')}"
    if venue:
        reference += f". {venue}"
    if publication.get('doi'):
        # The frontend turns a DOI at the end into a link
        reference = f"{reference.rstrip('.')}. https://doi.org/{publication['doi']}"
    return reference

def retrieve_and_prepare_citations_with_ids(
    vector_store, 
    query, 
    specific_file_ids=None,
    top_k=5,
    relevant_chunks=None
) -> Tuple[str, Dict[str, str], List[str], List[Document], Dict[str, str]]:
    """
    Retrieve the chunks best matching the query, plus passages of the selected papers.
    
    Args:
        vector_store: The paper library
        query: Query to search for
        specific_file_ids: Titles, URLs or source paths of papers that must be included
            (up to MAX_SELECTED_CHUNKS passages between them)
        top_k: Number of chunks to retrieve from the search
        relevant_chunks: Chunks already found for the query, best first, to use instead of searching
        
    Returns:
        Tuple containing:
        - context text, each chunk followed by its citation
        - citation ID -> reference text
        - citation IDs that must be cited: those of the selected papers
        - the chunks, most relevant first
        - citation ID -> URL
    """
    specific_file_ids = [fid for fid in specific_file_ids or [] if fid and str(fid).strip()]
    
    if relevant_chunks is None:
        log_rag_operation(f"🔍 Starting retrieval for query: '{query}'")
        # Reference sections are never added to the library
        relevant_chunks = vector_store.search(query, k=top_k)
        log_rag_operation(f"🔍 Retrieved {len(relevant_chunks)} relevant chunks via keyword search")
    
    # Rank by position in the search results; selected papers' other chunks score 0.7
    scores = {chunk.page_content: 1.0 - i / len(relevant_chunks) for i, chunk in enumerate(relevant_chunks)}
    chunks = {chunk.page_content: chunk for chunk in reversed(relevant_chunks)}
    
    selected = set()  # text of the selected papers' chunks
    if specific_file_ids:
        where = {"$or": [{field: {"$in": specific_file_ids}} for field in ("source", "title", "url")]}
        found = vector_store.get(where=where)
        passages = limit_selected_chunks(vector_store, query, where, found)
        for content, metadata in passages:
            selected.add(content)
            scores.setdefault(content, 0.7)
            chunks.setdefault(content, Document(page_content=content, metadata=metadata))
        log_rag_operation(f"📄 Using {len(passages)} of {len(found['documents'])} chunks from the selected papers")
    
    combined_chunks = sorted(chunks.values(), key=lambda chunk: scores[chunk.page_content], reverse=True)
    log_rag_operation(f"🔄 Combined total: {len(combined_chunks)} unique chunks, ranked by relevance")
    
    arxiv_ids = {arxiv_id(chunk.metadata.get('url')) for chunk in combined_chunks} - {None}
    publications = find_publications(
        sorted(arxiv_ids), os.path.join(os.path.dirname(vector_store.path), "publications.json")
    )
    
    references = {}
    url_mapping = {}
    required = {}  # ordered set
    context = ""
    for chunk in combined_chunks:
        metadata = chunk.metadata
        # Chunks of one paper are numbered Smith2020Title, Smith2020Title_1, ...; cite the paper
        cid = re.sub(r'_\d+$', '', metadata.get('citation_id') or generate_citation_id(metadata))
        metadata['base_citation_id'] = cid
        context += f"{chunk.page_content}\n[CITATION: {cid}]\n\n"
        if chunk.page_content in selected:
            required[cid] = True
        
        if cid not in references:
            references[cid] = format_reference(metadata, publications.get(arxiv_id(metadata.get('url'))))
            if metadata.get('url'):
                url_mapping[cid] = metadata['url']
    
    return context, references, list(required), combined_chunks, url_mapping

def process_citation_with_ids(answer_text: str, base_citation_ids: Dict[str, str]) -> str:
    """
    Extract citation IDs and append formatted references.
    Works with base citation IDs that are already normalized.
    
    Args:
        answer_text: The answer text with citations
        base_citation_ids: Dictionary mapping base citation IDs to references
        
    Returns:
        str: Answer with properly formatted reference section
    """
    # Extract used citations
    citation_pattern = r'\[CITATION: ([^\]]+)\]'
    matches = re.findall(citation_pattern, answer_text)
    used_citations = set(matches)
    
    # If no citations were found, return the original text
    if not used_citations:
        return answer_text
    
    # Format references section
    references_section = "\n\n\nReferences:\n\n"  # Extra spacing for better readability
    
    # Get base citations and sort them alphabetically
    sorted_citations = sorted(used_citations)
    
    # Add each reference
    for cid in sorted_citations:
        if cid in base_citation_ids:
            references_section += f"[{cid}] {base_citation_ids[cid]}\n"
    
    return answer_text + references_section

def perform_web_search(query: str) -> Optional[str]:
    """Search the web and return the result snippets as text, or None if the search failed."""
    try:
        log_rag_operation(f"🔍 Performing web search with query: '{query}'")
        results = DDGS(timeout=10).text(query, max_results=5, timelimit="y")
        web_results = " ".join(result["body"] for result in results)
        log_rag_operation(f"🌐 Retrieved web results ({len(web_results)} characters)")
        return web_results
    except Exception as e:
        log_rag_operation(f"⚠️ Web search failed: {str(e)}", level='WARNING')
        return None
