import os
import re
import json
import time
from typing import Dict, List, Tuple, Optional
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_chroma import Chroma
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
from utils.logging import log_rag_operation

def load_processed_chunks(processed_dir="../processed_chunks"):
    """Load all processed chunks from the processed directory."""
    all_documents = []
    
    if not os.path.exists(processed_dir):
        print(f"❌ Processed directory not found: {processed_dir}")
        return all_documents
        
    # Find all JSON files in the directory
    json_files = [f for f in os.listdir(processed_dir) if f.endswith("_chunks.json")]
    
    print(f"🔍 Loading chunks from {len(json_files)} files...")
    
    for json_file in json_files:
        file_path = os.path.join(processed_dir, json_file)
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                chunk_dicts = json.load(f)
                
            # Convert dictionaries back to Document objects
            documents = [
                Document(
                    page_content=chunk["page_content"],
                    metadata=chunk["metadata"]
                )
                for chunk in chunk_dicts
            ]
            
            all_documents.extend(documents)
            print(f"✅ Loaded {len(documents)} chunks from {json_file}")
            
        except Exception as e:
            print(f"❌ Error loading chunks from {json_file}: {e}")
    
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

def sanitize_text(text):
    if not isinstance(text, str):
        return text
        
    sanitized = text.encode('utf-8', errors='replace').decode('utf-8')
    sanitized = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', sanitized)
    
    return sanitized

def create_vector_store(chunks, embedding_model="text-embedding-3-large", persist_directory=None):
    """Set up a vector store with document chunks and add citation IDs to metadata."""
    print(f"📊 Embedding {len(chunks)} chunks and adding citation IDs...")
    
    # Generate citation IDs for each chunk
    id_counts = {}  # Track duplicate IDs to handle collisions
    
    for chunk in chunks:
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
    
    try:
        embeddings = OpenAIEmbeddings(model=embedding_model)
        
        # Create vector store
        if persist_directory:
            os.makedirs(persist_directory, exist_ok=True)
            vector_store = Chroma.from_documents(
                documents=chunks,
                embedding=embeddings,
                persist_directory=persist_directory
            )
            print(f"✅ Vector store created with citation IDs and persisted to {persist_directory}")
        else:
            vector_store = Chroma.from_documents(
                documents=chunks,
                embedding=embeddings
            )
            print(f"✅ In-memory vector store created with citation IDs")
            
        return vector_store
        
    except Exception as e:
        print(f"❌ Error creating vector store: {e}")
        raise
    
def build_vector_store(
    processed_dir: str = "../processed_chunks",
    vector_store_dir: str = "../vector_store",
    embedding_model: str = "text-embedding-3-large",
    force_rebuild: bool = False,
    batch_size: int = 50
) -> bool:
    
    if os.path.exists(vector_store_dir) and os.listdir(vector_store_dir) and not force_rebuild:
        print(f"✓ Vector store already exists at {vector_store_dir}")
        return True
    
    # Clear existing vector store if force_rebuild
    if force_rebuild and os.path.exists(vector_store_dir):
        import shutil
        shutil.rmtree(vector_store_dir)
        print(f"🗑️ Cleared existing vector store at {vector_store_dir}")
    
    # Load and filter chunks
    all_chunks = load_processed_chunks(processed_dir)
    non_reference_chunks = [chunk for chunk in all_chunks 
                          if not chunk.metadata.get('is_reference_section', False)]
    
    print(f"🧹 Filtered out {len(all_chunks) - len(non_reference_chunks)} reference chunks")
    print(f"✅ Proceeding with {len(non_reference_chunks)} non-reference chunks")
    
    # Add citation IDs
    for chunk in non_reference_chunks:
        if 'citation_id' not in chunk.metadata:
            chunk.metadata['citation_id'] = generate_citation_id(chunk.metadata)
    
    # Create embeddings
    embeddings = OpenAIEmbeddings(model=embedding_model)
    
    # Process in batches
    try:
        # First batch - create vector store
        first_batch = non_reference_chunks[:min(batch_size, len(non_reference_chunks))]
        print(f"🔄 Creating vector store with first batch of {len(first_batch)} chunks...")
        
        Chroma.from_documents(
            documents=first_batch,
            embedding=embeddings,
            persist_directory=vector_store_dir
        )
        
        # Process remaining batches
        remaining_chunks = non_reference_chunks[batch_size:]
        
        if remaining_chunks:
            # Load the vector store
            vector_store = Chroma(
                persist_directory=vector_store_dir,
                embedding_function=embeddings
            )
            
            # Process in batches
            for i in range(0, len(remaining_chunks), batch_size):
                end_idx = min(i + batch_size, len(remaining_chunks))
                current_batch = remaining_chunks[i:end_idx]
                print(f"🔄 Processing batch of {len(current_batch)} chunks...")
                
                # Add documents to existing store
                vector_store.add_documents(current_batch)
                print(f"✅ Added batch to vector store")
        
        print(f"✅ Successfully built vector store with {len(non_reference_chunks)} chunks")
        return True
    
    except Exception as e:
        print(f"❌ Error building vector store: {str(e)}")
        return False

def load_vector_store(vector_store_dir, embedding_model="text-embedding-3-large"):
    """
    Load an existing vector store from disk.
    
    Args:
        vector_store_dir: Directory containing the persisted vector store
        embedding_model: Name of the embedding model to use
        
    Returns:
        The loaded vector store or None if it doesn't exist
    """
    if not os.path.exists(vector_store_dir) or not os.listdir(vector_store_dir):
        print(f"❌ Vector store not found at {vector_store_dir}")
        return None
    
    try:
        print(f"🔄 Loading vector store from {vector_store_dir}...")
        embeddings = OpenAIEmbeddings(model=embedding_model)
        vector_store = Chroma(
            persist_directory=vector_store_dir,
            embedding_function=embeddings
        )
        print(f"✅ Vector store successfully loaded from {vector_store_dir}")
        return vector_store
    except Exception as e:
        print(f"❌ Error loading vector store: {str(e)}")
        return None
    
def add_citation_ids_to_existing_store(vector_store):
    """Add citation IDs to documents in an existing vector store."""
    print(f"🔄 Adding citation IDs to existing vector store...")
    
    try:
        # Get all documents from the store
        all_docs = vector_store.get()
        all_metadatas = all_docs["metadatas"]
        all_documents = all_docs["documents"]
        ids = all_docs["ids"]
        
        # Track updated documents
        updated_docs = []
        id_counts = {}  # Track duplicate IDs to handle collisions
        
        # Process each document
        for i, (doc_content, metadata, doc_id) in enumerate(zip(all_documents, all_metadatas, ids)):
            # Skip if document already has a citation_id
            if 'citation_id' in metadata and metadata['citation_id']:
                continue
                
            # Generate base citation ID
            base_id = generate_citation_id(metadata)
            
            # Handle potential collisions
            if base_id in id_counts:
                id_counts[base_id] += 1
                citation_id = f"{base_id}_{id_counts[base_id]}"
            else:
                id_counts[base_id] = 0
                citation_id = base_id
            
            # Add citation ID to metadata
            metadata['citation_id'] = citation_id
            
            # Create updated document
            updated_docs.append((doc_id, metadata))
        
        print(f"🔄 Updating {len(updated_docs)} documents with citation IDs...")
        
        # Update documents in batches to avoid overwhelming the store
        batch_size = 50
        for i in range(0, len(updated_docs), batch_size):
            batch = updated_docs[i:i+batch_size]
            
            # Update metadata for this batch
            ids_batch = [item[0] for item in batch]
            metadatas_batch = [item[1] for item in batch]
            
            # Update the vector store
            vector_store._collection.update(
                ids=ids_batch,
                metadatas=metadatas_batch
            )
            
            print(f"✅ Updated batch {i//batch_size + 1}/{(len(updated_docs)-1)//batch_size + 1}")
        
        # Persist if the vector store supports it
        if hasattr(vector_store, "persist") and callable(getattr(vector_store, "persist")):
            vector_store.persist()
            print("✅ Changes persisted to disk")
        
        print(f"✅ Successfully added citation IDs to {len(updated_docs)} documents")
        return vector_store
        
    except Exception as e:
        print(f"❌ Error adding citation IDs: {e}")
        raise

def retrieve_by_citation_id(vector_store, citation_id):
    """Retrieve documents with a specific citation ID."""
    results = vector_store.get(
        where={"citation_id": citation_id}
    )
    
    if not results["documents"]:
        print(f"❌ No documents found with citation ID: {citation_id}")
        return []
    
    # Create Document objects from results
    documents = [
        Document(
            page_content=content,
            metadata=metadata
        )
        for content, metadata in zip(results["documents"], results["metadatas"])
    ]
    
    print(f"✅ Retrieved {len(documents)} documents with citation ID: {citation_id}")
    return documents

def update_vector_store(vector_store, new_chunks_dir="../new_chunks", embedding_model="text-embedding-3-large", batch_size=50):
    """
    Update an existing vector store with new document chunks, avoiding duplicates and filtering out reference sections.
    Uses batch operations for better performance and memory management.
    
    Args:
        vector_store: Existing vector store to update
        new_chunks_dir: Directory containing new chunks to add
        embedding_model: Name of the embedding model to use
        batch_size: Number of chunks to process in each batch (default: 100)
        
    Returns:
        Updated vector store
    """
    # Load new chunks
    new_chunks = load_processed_chunks(processed_dir=new_chunks_dir)
    
    if not new_chunks:
        print(f"❌ No new chunks found in {new_chunks_dir}")
        return vector_store
    
    print(f"📊 Found {len(new_chunks)} chunks in {new_chunks_dir}")
    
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
        
        print(f"🔖 Generating citation IDs for new chunks...")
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
        
        # Add unique documents to the existing vector store using batch operations
        print(f"🔄 Adding documents in batches of {batch_size}...")
        
        total_batches = (len(unique_chunks) - 1) // batch_size + 1
        
        for i in range(0, len(unique_chunks), batch_size):
            end_idx = min(i + batch_size, len(unique_chunks))
            current_batch = unique_chunks[i:end_idx]
            current_batch_num = i // batch_size + 1
            
            print(f"🔄 Processing batch {current_batch_num}/{total_batches} ({len(current_batch)} chunks)...")
            
            # Process each document individually to avoid failing the entire batch
            successful_docs = []
            for doc in current_batch:
                try:
                    # Sanitize document content
                    doc.page_content = sanitize_text(doc.page_content)
                    
                    # Sanitize metadata values
                    for key, value in doc.metadata.items():
                        if isinstance(value, str):
                            doc.metadata[key] = sanitize_text(value)
                            
                    successful_docs.append(doc)
                except Exception as doc_error:
                    print(f"⚠️ Error processing document: {doc_error}")
                    continue
            
            # Add successfully processed documents as a batch
            if successful_docs:
                try:
                    vector_store.add_documents(successful_docs)
                    print(f"✅ Successfully added {len(successful_docs)}/{len(current_batch)} documents in batch {current_batch_num}")
                except Exception as batch_error:
                    print(f"❌ Error adding batch {current_batch_num}: {batch_error}")
        
        # If the vector store was persisted, persist the updated version
        persist_directory = getattr(vector_store, "_persist_directory", None)
        if persist_directory:
            # Try to persist using the persist method if it exists
            try:
                if hasattr(vector_store, "persist"):
                    print(f"💾 Persisting changes to disk...")
                    vector_store.persist()
                    print(f"✅ Vector store updated and persisted to {persist_directory}")
                else:
                    # For newer versions, we might need to recreate with same persist_directory
                    print(f"ℹ️ Vector store updated in memory. To persist changes, you may need to call:")
                    print(f"   vector_store = Chroma.from_documents(documents=[], embedding=embeddings, persist_directory='{persist_directory}')")
            except Exception as persist_error:
                print(f"⚠️ Could not automatically persist vector store: {persist_error}")
                print(f"ℹ️ Changes are in memory. To manually persist, you may need to recreate the store.")
        else:
            print(f"✅ In-memory vector store updated with {len(unique_chunks)} new chunks (all with citation IDs)")
        
        print(f"🎉 Successfully completed update operation!")
        print(f"📈 Added {len(unique_chunks)} new chunks in {total_batches} batches")
        
        return vector_store
        
    except Exception as e:
        print(f"❌ Error updating vector store: {e}")
        raise
            
def retrieve_and_prepare_citations(
    vector_store, 
    query, 
    specific_file_id=None, 
    specific_file_metadata=None,
    top_k=5
) -> Tuple[str, Dict[int, str], List[int], List[Document]]:
    """
    Retrieve relevant chunks plus specific document chunks and prepare citations.
    
    Args:
        vector_store: Vector store for retrieval
        query: Query to search for
        specific_file_id: Identifier of a specific file to include in results (e.g., filename)
        specific_file_metadata: Dictionary of metadata key-value pairs to filter for specific file
            (e.g., {'title': 'Paper Title'} or {'source': 'filename.pdf'})
        top_k: Number of chunks to retrieve from similarity search
        
    Returns:
        Tuple containing:
        - formatted context with citations
        - citation numbers mapping
        - list of citation numbers that must be included
        - list of relevant chunks
    """
    # Step 1: Get the relevant chunks based on vector similarity
    retriever = vector_store.as_retriever(search_kwargs={"k": top_k})
    relevant_chunks = retriever.invoke(query)
    
    print(f"🔍 Retrieved {len(relevant_chunks)} relevant chunks via similarity search")
    
    # Step 2: Filter for specific file chunks if requested
    specific_file_chunks = []
    if specific_file_id or specific_file_metadata:
        # Get all documents from the collection
        all_docs = vector_store.get()
        all_metadatas = all_docs["metadatas"]
        all_documents = all_docs["documents"]
        
        # Build filter criteria
        matches = []
        for i, metadata in enumerate(all_metadatas):
            match = True
            
            # Check for specific file ID
            if specific_file_id:
                # Check various potential ID fields
                potential_id_fields = ['source', 'filename', 'file_id', 'id', 'title']
                id_match = False
                for field in potential_id_fields:
                    if field in metadata and metadata[field] == specific_file_id:
                        id_match = True
                        break
                if not id_match:
                    match = False
            
            # Check for specific metadata criteria
            if specific_file_metadata and match:
                for key, value in specific_file_metadata.items():
                    if key not in metadata or metadata[key] != value:
                        match = False
                        break
            
            if match:
                matches.append(i)
        
        # Create Document objects for matches
        for idx in matches:
            specific_file_chunks.append(Document(
                page_content=all_documents[idx],
                metadata=all_metadatas[idx]
            ))
        
        print(f"📄 Retrieved {len(specific_file_chunks)} chunks from specified file")
    
    # Step 3: Combine both sets of chunks, removing duplicates
    # Create a set to track unique chunks
    combined_chunks = []
    seen_content = set()
    
    # Add specific file chunks first
    for chunk in specific_file_chunks:
        content_hash = hash(chunk.page_content)
        if content_hash not in seen_content:
            combined_chunks.append(chunk)
            seen_content.add(content_hash)
    
    # Then add similarity-based chunks
    for chunk in relevant_chunks:
        content_hash = hash(chunk.page_content)
        if content_hash not in seen_content:
            combined_chunks.append(chunk)
            seen_content.add(content_hash)
    
    print(f"🔄 Combined total: {len(combined_chunks)} unique chunks")
    
    # Step 4: Group chunks by source document to reduce duplicate citations
    doc_groups = {}
    for chunk in combined_chunks:
        # Get key identifying information from metadata
        title = chunk.metadata.get('title', 'Unknown Title')
        authors = chunk.metadata.get('authors', 'Unknown Authors')
        year = chunk.metadata.get('year', '')
        
        # Create a unique document identifier
        doc_id = f"{title}|{authors}|{year}"
        
        if doc_id not in doc_groups:
            doc_groups[doc_id] = {
                'title': title,
                'authors': authors, 
                'year': year,
                'venue': chunk.metadata.get('venue', ''),
                'chunks': []
            }
        
        doc_groups[doc_id]['chunks'].append(chunk)
    
    # Step 5: Create citation mapping
    citation_numbers = {}  # Maps number to full reference
    
    # Assign a citation number to each unique document
    for i, (doc_id, doc_info) in enumerate(doc_groups.items()):
        citation_num = i + 1  # Start numbering from 1
        
        # Create reference string
        reference = f"{doc_info['authors']} ({doc_info['year']}). {doc_info['title']}"
        if doc_info['venue']:
            reference += f". {doc_info['venue']}"
        
        # Store the citation mapping
        citation_numbers[citation_num] = reference
        
        # Assign this citation number to all chunks from this document
        for chunk in doc_info['chunks']:
            chunk.metadata['citation_number'] = citation_num
    
    # Step 6: Format context with citations
    formatted_context = ""
    for chunk in combined_chunks:
        citation_number = chunk.metadata['citation_number']
        formatted_context += f"{chunk.page_content}\n[CITATION: {citation_number}]\n\n"
    
    # Print the citation mapping for debugging
    print("\nCitation mapping:")
    for num, ref in citation_numbers.items():
        truncated_ref = ref[:80] + "..." if len(ref) > 80 else ref
        print(f"[{num}] -> {truncated_ref}")
    
    # List of citation numbers that must be included (all of them)
    required_citations = list(citation_numbers.keys())
    
    return formatted_context, citation_numbers, required_citations, combined_chunks

def retrieve_and_prepare_citations_with_ids(
    vector_store, 
    query, 
    specific_file_ids=None,
    specific_file_metadata=None,
    top_k=5,
    exclude_references=True
) -> Tuple[str, Dict[str, str], List[str], List[Document]]:
    """
    Retrieve relevant chunks plus specific document chunks, rank them by relevance, and prepare citations.
    Uses base citation IDs throughout the process. Supports multiple file IDs.
    
    Args:
        vector_store: Vector store for retrieval
        query: Query to search for
        specific_file_ids: Single identifier or list of identifiers of specific files to include
        specific_file_metadata: Dictionary of metadata key-value pairs to filter
        top_k: Number of chunks to retrieve from similarity search
        
    Returns:
        Tuple containing formatted context, citation mapping, required citation IDs, and relevant chunks
    """
    
    # Ensure specific_file_ids is a list if provided
    if specific_file_ids is None:
        specific_file_ids = []
    elif not isinstance(specific_file_ids, list):
        specific_file_ids = [specific_file_ids]  # Convert single ID to list
    
    # Filter out empty/None values
    specific_file_ids = [fid for fid in specific_file_ids if fid and str(fid).strip()]
    
    print(f"🔍 Processing specific_file_ids: {specific_file_ids}")
    log_rag_operation(f"🔍 Processing specific_file_ids: {specific_file_ids}")
        
    retriever_kwargs = {"k": top_k}
    
    if exclude_references:
        # Add filter to exclude reference sections
        retriever_kwargs["filter"] = {
            "is_reference_section": {"$ne": True}
        }
        
    # Step 1: Get the relevant chunks based on vector similarity
    retriever = vector_store.as_retriever(search_kwargs=retriever_kwargs)
    relevant_chunks = retriever.invoke(query)
    log_rag_operation(f"🔍 Starting retrieval for query: '{query}'")
    
    # Preserve the similarity scores from the retriever if available
    similarity_scores = {}
    for i, chunk in enumerate(relevant_chunks):
        # If the metadata contains a score field, use it
        if hasattr(chunk, 'metadata') and 'score' in chunk.metadata:
            similarity_scores[hash(chunk.page_content)] = chunk.metadata['score']
        # Otherwise assign descending scores based on position
        else:
            similarity_scores[hash(chunk.page_content)] = 1.0 - (i * (1.0 / len(relevant_chunks)))
    
    print(f"🔍 Retrieved {len(relevant_chunks)} relevant chunks via similarity search")
    log_rag_operation(f"🔍 Retrieved {len(relevant_chunks)} relevant chunks via similarity search")
    
    # Step 2: Get specific file chunks if requested
    specific_file_chunks = []
    if specific_file_ids or specific_file_metadata:
        # Get all documents from the collection
        all_docs = vector_store.get()
        all_metadatas = all_docs["metadatas"]
        all_documents = all_docs["documents"]
        
        # Build filter criteria
        matches = []
        for i, metadata in enumerate(all_metadatas):
            match = True
            
            # Check for specific file IDs
            if specific_file_ids:
                # Check various potential ID fields
                potential_id_fields = ['source', 'title', 'url']
                id_match = False
                for field in potential_id_fields:
                    # Check if the field value matches any of the provided IDs
                    if field in metadata and metadata[field] in specific_file_ids:
                    # if field in metadata and metadata[field] is not None and metadata[field] in specific_file_ids:
                        id_match = True
                        break
                    # if (field in metadata and 
                    #     metadata[field] is not None and 
                    #     str(metadata[field]).strip() and
                    #     str(metadata[field]) in [str(fid) for fid in specific_file_ids]):
                    #     id_match = True
                    #     break
                if not id_match:
                    match = False
            
            # Check for specific file IDs (now titles)
            # if specific_file_ids:
            #     # Prioritize matching by title
            #     id_match = False
                
            #     # Direct title match
            #     if 'title' in metadata and metadata['title']:
            #         # Check if any specific_file_id exactly matches the title
            #         for file_id in specific_file_ids:
            #             if file_id == metadata['title'].lower():
            #                 id_match = True
            #                 print(f"✅ Found exact title match: {metadata['title']}")
            #                 break
                
            #     # If no title match, check other fields as fallback
            #     if not id_match:
            #         for field in ['source', 'filename', 'file_id', 'id']:
            #             if field in metadata and metadata[field]:
            #                 for file_id in specific_file_ids:
            #                     if file_id == metadata[field]:
            #                         id_match = True
            #                         print(f"✅ Found match for '{field}': {metadata[field]}")
            #                         break
            #                 if id_match:
            #                     break
                
                if not id_match:
                    match = False
            
            # Check for specific metadata criteria
            if specific_file_metadata and match:
                for key, value in specific_file_metadata.items():
                    if key not in metadata or metadata[key] != value:
                        match = False
                        break
            
            if match:
                matches.append(i)
            
            # print(f"All matches chunks: {matches}")
        
        # Create Document objects for matches
        for idx in matches:
            specific_file_chunks.append(Document(
                page_content=all_documents[idx],
                metadata=all_metadatas[idx]
            ))
            
            # Assign a base relevance score to specific file chunks (0.7 by default)
            # This ensures they're considered but not automatically prioritized over similarity results
            content_hash = hash(all_documents[idx])
            if content_hash not in similarity_scores:
                similarity_scores[content_hash] = 0.7
        
        print(f"📄 Retrieved {len(specific_file_chunks)} chunks from specified file")
        log_rag_operation(f"📄 Retrieved {len(specific_file_chunks)} chunks from specified file")
    
    # Step 3: Combine both sets of chunks, removing duplicates
    combined_chunks = []
    seen_content = set()
    
    # Collect all unique chunks
    for chunk in relevant_chunks + specific_file_chunks:
        content_hash = hash(chunk.page_content)
        if content_hash not in seen_content:
            combined_chunks.append(chunk)
            seen_content.add(content_hash)
    
    # Step 4: Sort all chunks by relevance score
    combined_chunks.sort(
        key=lambda x: similarity_scores.get(hash(x.page_content), 0.0),
        reverse=True  # Higher scores first
    )
    
    print(f"🔄 Combined total: {len(combined_chunks)} unique chunks, ranked by relevance")
    log_rag_operation(f"🔄 Combined total: {len(combined_chunks)} unique chunks, ranked by relevance")
    
    # Step 5: Create a mapping from chunks to their original citation_ids and from original citation_ids to base citation_ids
    chunk_to_orig_cid = {}
    orig_to_base_cid = {}
    
    # Step 6: Ensure all chunks have citation_ids and create base citation_ids
    base_citation_ids = {}  # Maps base_citation_id to reference information
    required_base_citation_ids = []  # List of base_citation_ids that must be included
    url_mapping = {}
    
    for chunk in combined_chunks:
        # Check if chunk already has a citation_id
        if 'citation_id' not in chunk.metadata or not chunk.metadata['citation_id']:
            # Generate a citation ID if missing
            chunk.metadata['citation_id'] = generate_citation_id(chunk.metadata)
        
        # Get original citation ID and create base version (remove any numeric suffix)
        orig_citation_id = chunk.metadata['citation_id']
        base_citation_id = re.sub(r'_\d+$', '', orig_citation_id)
        
        # Store mapping from chunk to original citation ID
        chunk_to_orig_cid[hash(chunk.page_content)] = orig_citation_id
        
        # Store mapping from original citation ID to base citation ID
        orig_to_base_cid[orig_citation_id] = base_citation_id
        
        # Store base citation ID in metadata for easy access
        chunk.metadata['base_citation_id'] = base_citation_id
        
        # Add to required citations if not already included
        if base_citation_id not in required_base_citation_ids:
            required_base_citation_ids.append(base_citation_id)
        
        # Create reference information if not already in mapping
        if base_citation_id not in base_citation_ids:
            # Get key identifying information from metadata
            title = chunk.metadata.get('title', 'Unknown Title')
            authors = chunk.metadata.get('authors', 'Unknown Authors')
            year = chunk.metadata.get('year', '')
            venue = chunk.metadata.get('venue', '')
            url = chunk.metadata.get('url', '')
            
            # Store URL in mapping if found
            if url and base_citation_id not in url_mapping:
                url_mapping[base_citation_id] = url
            
            # Create reference string
            reference = f"{authors} ({year}). {title}"
            if venue:
                reference += f". {venue}"
            
            # Store the citation mapping
            base_citation_ids[base_citation_id] = reference
    
    # Step 7: Format context with base citation_ids
    formatted_context = ""
    for chunk in combined_chunks:
        base_citation_id = chunk.metadata['base_citation_id']
        formatted_context += f"{chunk.page_content}\n[CITATION: {base_citation_id}]\n\n"
    
    # Print the citation mapping for debugging
    print("\nBase citation mapping:")
    for cid, ref in base_citation_ids.items():
        truncated_ref = ref[:80] + "..." if len(ref) > 80 else ref
        print(f"[{cid}] -> {truncated_ref}")
    
    return formatted_context, base_citation_ids, required_base_citation_ids, combined_chunks, url_mapping

def process_citations(answer_text: str, citation_numbers: Dict[int, str]) -> str:
    """
    Extract citations from the answer and append formatted references.
    
    Args:
        answer_text: The answer text with citations
        citation_numbers: Dictionary mapping citation numbers to references
        
    Returns:
        str: Answer with properly formatted reference section
    """
    # Extract used citations
    citation_pattern = r'\[(\d+)\]'
    matches = re.findall(citation_pattern, answer_text)
    used_citations = set(int(match) for match in matches)
    
    # Format references section
    if not used_citations:
        return answer_text
        
    references_section = "\n\nReferences:\n"
    
    # Get used citations and sort them
    sorted_used_citations = sorted(used_citations)
    
    # Only include citations that were actually used
    for num in sorted_used_citations:
        if num in citation_numbers:
            references_section += f"[{num}] {citation_numbers[num]}\n"
    
    return answer_text + references_section

def process_without_citations(answer_text: str, citation_numbers: Dict[int, str]) -> str:
    """
    Extract citations from the answer and append formatted references.
    
    Args:
        answer_text: The answer text with citations
        citation_numbers: Dictionary mapping citation numbers to references
        
    Returns:
        str: Answer with properly formatted reference section
    """
    # Extract used citations
    citation_pattern = r'\[(\d+)\]'
    matches = re.findall(citation_pattern, answer_text)
    used_citations = set(int(match) for match in matches)
    
    # Format references section
    if not used_citations:
        return answer_text
    
    return answer_text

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
    """
    Perform a web search using DuckDuckGo.
    
    Args:
        query: Query to search for
        
    Returns:
        Optional[str]: Web search results or None if search failed
    """
    try:
        print(f"🔍 Performing web search with query: '{query}'")
        log_rag_operation(f"🔍 Performing web search with query: '{query}'")
        ddg_search = DuckDuckGoSearchAPIWrapper()
        web_results = ddg_search.run(query)
        print(f"🌐 Retrieved web results ({len(web_results)} characters)")
        log_rag_operation(f"🌐 Retrieved web results ({len(web_results)} characters)")
        return web_results
    except Exception as e:
        print(f"⚠️ Web search failed: {str(e)}")
        log_rag_operation(f"⚠️ Web search failed: {str(e)}", level='WARNING')
        return None