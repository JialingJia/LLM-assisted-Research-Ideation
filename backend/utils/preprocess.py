import os
import json
import PyPDF2
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import tiktoken
from tqdm import tqdm
import time
import re
from utils.logging import log_rag_operation

def sanitize_text(text):
    if not isinstance(text, str):
        return text
        
    sanitized = text.encode('utf-8', errors='replace').decode('utf-8')
    sanitized = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', sanitized)
    
    return sanitized

def extract_text_with_pypdf(pdf_path):
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            text = ""
            
            # Extract text from each page with page numbers
            for page_num in tqdm(range(len(reader.pages)), desc=f"Reading {os.path.basename(pdf_path)}"):
                try:
                    page = reader.pages[page_num]
                    page_text = page.extract_text() or ""
                    if page_text:
                        sanitized_text = sanitize_text(page_text)
                        text += f"[Page {page_num + 1}]\n{sanitized_text}\n\n"
                except Exception as e:
                    print(f"⚠️ Error extracting text from page {page_num + 1}: {e}")
                    
            return text
    except Exception as e:
        print(f"❌ Error reading PDF {pdf_path}: {e}")
        return ""

def get_pdf_files_from_directory(directory_path):

    pdf_files = []
    
    if os.path.isdir(directory_path):
        for filename in os.listdir(directory_path):
            if filename.lower().endswith('.pdf'):
                pdf_path = os.path.join(directory_path, filename)
                pdf_files.append(pdf_path)
                
        print(f"📄 Found {len(pdf_files)} PDF files in {directory_path}")
    else:
        print(f"❌ Directory not found: {directory_path}")
        
    return pdf_files

def load_metadata_for_pdf(pdf_path):

    # Try to load the corresponding JSON metadata file
    metadata_path = os.path.splitext(pdf_path)[0] + ".json"
    
    if os.path.exists(metadata_path):
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error loading metadata from {metadata_path}: {e}")
            
    # Alternative: try to find metadata in the summary file
    summary_path = os.path.join(os.path.dirname(pdf_path), "download_summary.json")
    
    if os.path.exists(summary_path):
        try:
            with open(summary_path, 'r', encoding='utf-8') as f:
                summary = json.load(f)
                for entry in summary:
                    if entry.get("file_path") == pdf_path:
                        return entry.get("metadata", {})
        except Exception as e:
            print(f"⚠️ Error loading metadata from summary: {e}")
            
    print(f"⚠️ No metadata found for {os.path.basename(pdf_path)}")
    return {}

def num_tokens(text):

    try:
        encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
        tokens = encoding.encode(text)
        return len(tokens)
    except Exception:
        # Fallback to approximate token count
        return len(text.split()) * 1.3

def extract_texts_from_pdfs(pdf_dir):

    pdf_files = get_pdf_files_from_directory(pdf_dir)
    texts = []
    
    print(f"📚 Processing {len(pdf_files)} PDF files...")
    
    for pdf_path in pdf_files:
        text = extract_text_with_pypdf(pdf_path)
        texts.append(text)
        
    return texts, pdf_files

def detect_reference_section(text):
    
    reference_headers = [
        r'\n[^\n]*References[^\n]*\n',
        r'\n[^\n]*Bibliography[^\n]*\n',
        r'\n[^\n]*Works Cited[^\n]*\n',
        r'\n[^\n]*Literature Cited[^\n]*\n',
        r'\n[^\n]*Reference List[^\n]*\n',
        r'\n[^\n]*Citations[^\n]*\n',
    ]
    
    # Find the earliest occurrence of any reference header pattern
    earliest_pos = -1
    
    for pattern in reference_headers:
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        if matches:
            # Get the position of the first match
            pos = matches[0].start()
            if earliest_pos == -1 or pos < earliest_pos:
                earliest_pos = pos
    
    # If no explicit header is found, try to detect reference patterns
    if earliest_pos == -1:
        # Look for patterns like "[1] Author, T. (Year)." or "Author, T. (Year)."
        # These patterns often indicate the beginning of a reference list
        reference_patterns = [
            r'\n\s*\[\d+\]\s+[A-Z][a-z]+,\s+[A-Z]',  # Numbered references
            r'\n\s*[A-Z][a-z]+,\s+[A-Z]\.\s+\(\d{4}\)',  # Author, A. (Year)
            r'\n\s*[A-Z][a-z]+\s+[A-Z][a-z]*\s+\(\d{4}\)',  # Author Name (Year)
        ]
        
        for pattern in reference_patterns:
            matches = list(re.finditer(pattern, text))
            if matches:
                # Check if we have multiple consecutive matches, indicating a reference list
                if len(matches) >= 3:
                    consecutive = True
                    for i in range(1, len(matches)):
                        # Check if matches are reasonably close together
                        if matches[i].start() - matches[i-1].end() > 500:  # 500 chars max between refs
                            consecutive = False
                            break
                    
                    if consecutive:
                        earliest_pos = matches[0].start()
                        break
    
    return earliest_pos

def filter_reference_section(text):
    """
    Filter out the reference section from the text.
    
    Args:
        text (str): Full text of the document
        
    Returns:
        str: Text with reference section removed
        str: Reference section text (empty if none found)
    """
    ref_start_pos = detect_reference_section(text)
    
    if ref_start_pos == -1:
        return text, ""
    
    # Look for the next section after references
    next_section_patterns = [
        r'\n[^\n]*Appendix[^\n]*\n',
        r'\n[^\n]*Supplementary Material[^\n]*\n',
        r'\n[^\n]*Acknowledgements[^\n]*\n',
    ]
    
    ref_end_pos = len(text)
    for pattern in next_section_patterns:
        matches = list(re.finditer(pattern, text[ref_start_pos:], re.IGNORECASE))
        if matches:
            # Update the end position if we find a section after references
            pos = ref_start_pos + matches[0].start()
            if pos < ref_end_pos:
                ref_end_pos = pos
    
    # Extract the content before references and the references section
    content = text[:ref_start_pos].strip()
    references = text[ref_start_pos:ref_end_pos].strip()
    
    return content, references

def split_text_into_chunks(text, metadata=None, chunk_size=1000, chunk_overlap=200, filter_references=True):

    if not text:
        return []
    
    # Filter out references if requested
    references_text = ""
    if filter_references:
        text, references_text = filter_reference_section(text)
        if metadata is not None:
            # Store whether references were found in the metadata
            metadata = {**metadata, "has_references": bool(references_text)}
    
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=num_tokens,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    if metadata:
        # Create a single document with metadata first
        doc = Document(page_content=text, metadata=metadata)
        # Split the document, which will preserve metadata
        chunks = text_splitter.split_documents([doc])
    else:
        # Split text without metadata
        chunks = text_splitter.create_documents([text])
    
    # Create a separate chunk for references if they exist and are substantial
    if references_text and len(references_text) > 50:
        references_metadata = metadata.copy() if metadata else {}
        references_metadata["is_reference_section"] = True
        references_doc = Document(page_content=references_text, metadata=references_metadata)
        
        # Only add references as a separate document, don't split it into chunks
        # This keeps the references together and clearly marked
        chunks.append(references_doc)
    
    return chunks

def detect_document_sections(text):

    section_patterns = [
        r'Abstract',
        r'Introduction',
        r'Background',
        r'Literature Review',
        r'Related Work',
        r'Method(?:s|ology)?',
        r'Experiment(?:s|al Setup)?',
        r'Results(?: and Discussion)?',
        r'Discussion',
        r'Conclusion(?:s)?',
        r'Future Work',
        r'Acknowledgement(?:s)?',
        r'Appendix',
        r'Supplementary Material(?:s)?'
    ]
    
    # Compile patterns to look for section headers
    # We're looking for patterns like "\nSection Title\n" or "\n1. Section Title\n"
    compiled_patterns = [
        re.compile(fr'\n\s*(?:\d+\.?\s+)?{pattern}\s*\n', re.IGNORECASE)
        for pattern in section_patterns
    ]
    
    sections = []
    
    # Find all section headers
    for i, pattern in enumerate(compiled_patterns):
        for match in pattern.finditer(text):
            # Extract the actual section name from the match
            section_name = match.group(0).strip()
            # Remove numbers and extra whitespace
            section_name = re.sub(r'^\s*\d+\.?\s+', '', section_name)
            section_name = section_name.strip()
            
            start_pos = match.start()
            sections.append((section_name, start_pos, None))  # End position will be filled later
    
    # Sort sections by their starting position
    sections.sort(key=lambda x: x[1])
    
    # Fill in end positions
    for i in range(len(sections) - 1):
        sections[i] = (sections[i][0], sections[i][1], sections[i+1][1])
    
    # Set the end position of the last section to the end of the document
    if sections:
        sections[-1] = (sections[-1][0], sections[-1][1], len(text))
    
    return sections

def split_text_with_structure_awareness(text, metadata=None, chunk_size=1000, chunk_overlap=200):

    if not text:
        return []
    
    # First, filter out references
    main_text, references_text = filter_reference_section(text)
    
    # Detect sections in the document
    sections = detect_document_sections(main_text)
    
    # If no sections were detected, fall back to standard chunking
    if not sections:
        return split_text_into_chunks(main_text, metadata, chunk_size, chunk_overlap, False)
    
    # Create a text splitter for chunking within sections
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=num_tokens,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    all_chunks = []
    
    # Process each section
    for section_name, start_pos, end_pos in sections:
        # Extract the section text
        section_text = main_text[start_pos:end_pos]
        
        # Create section-specific metadata
        section_metadata = metadata.copy() if metadata else {}
        if section_name is not None:
            section_metadata["section"] = section_name
        
        # Split the section into chunks
        if len(section_text) > chunk_size:
            # For longer sections, use the text splitter
            section_doc = Document(page_content=section_text, metadata=section_metadata)
            section_chunks = text_splitter.split_documents([section_doc])
            
            # Update the metadata to include position within section
            for i, chunk in enumerate(section_chunks):
                position = "beginning" if i == 0 else "end" if i == len(section_chunks) - 1 else "middle"
                if position is not None:
                    chunk.metadata["section_position"] = position
                if i is not None:
                    chunk.metadata["chunk_index_in_section"] = i
            
            all_chunks.extend(section_chunks)
        else:
            # For shorter sections, keep as a single chunk
            section_metadata["section_position"] = "complete"
            section_metadata["chunk_index_in_section"] = 0
            chunk = Document(page_content=section_text, metadata=section_metadata)
            all_chunks.append(chunk)
    
    # Add references as a separate document with appropriate metadata
    if references_text:
        references_metadata = metadata.copy() if metadata else {}
        references_metadata["section"] = "References"
        references_metadata["is_reference_section"] = True
        references_doc = Document(page_content=references_text, metadata=references_metadata)
        all_chunks.append(references_doc)
    
    return all_chunks

def process_papers_with_metadata(pdf_dir, output_dir="processed_chunks", chunk_size=1000, chunk_overlap=200, structure_aware=True):

    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Create a tracking file to record processed PDFs
    processed_log_path = os.path.join(output_dir, "processed_pdfs.json")
    processed_pdfs = {}
    
    # Load record of previously processed PDFs if it exists
    if os.path.exists(processed_log_path):
        try:
            with open(processed_log_path, 'r', encoding='utf-8') as f:
                processed_pdfs = json.load(f)
            print(f"📋 Loaded record of {len(processed_pdfs)} previously processed PDFs")
        except Exception as e:
            print(f"⚠️ Error loading processed PDFs log: {e}")
    
    # Get all PDF files in the directory
    all_pdf_files = get_pdf_files_from_directory(pdf_dir)
    
    # Get all abstract-only JSON files
    abstract_only_files = []
    for filename in os.listdir(pdf_dir):
        if filename.endswith("_abstract_only.json"):
            abstract_only_files.append(os.path.join(pdf_dir, filename))
            
    print(f"📚 Found {len(abstract_only_files)} abstract-only files")
    
    # Filter to only new or modified PDFs
    new_or_modified_pdfs = []
    for pdf_path in all_pdf_files:
        file_stat = os.stat(pdf_path)
        file_size = file_stat.st_size
        
        pdf_basename = os.path.basename(pdf_path)
        
        # Check if file exists in log with same size and modification time
        if (pdf_basename in processed_pdfs and 
            processed_pdfs[pdf_basename].get('size') == file_size):
            print(f"⏩ Skipping already processed PDF: {pdf_basename}")
            continue
        
        new_or_modified_pdfs.append(pdf_path)
    
    # Filter to only new abstract-only files
    new_abstract_files = []
    for abstract_path in abstract_only_files:
        file_stat = os.stat(abstract_path)
        file_size = file_stat.st_size
        
        abstract_basename = os.path.basename(abstract_path)
        
        # Check if file exists in log with same size
        if (abstract_basename in processed_pdfs and 
            processed_pdfs[abstract_basename].get('size') == file_size):
            print(f"⏩ Skipping already processed abstract: {abstract_basename}")
            continue
        
        new_abstract_files.append(abstract_path)
    
    print(f"🆕 Found {len(new_or_modified_pdfs)} new or modified PDFs and {len(new_abstract_files)} new abstract files to process")
    
    # If no new PDFs to process, return an empty list
    if not new_or_modified_pdfs and not new_abstract_files:
        print("ℹ️ No new files to process")
        return []
    
    # Extract text only from new or modified PDFs
    texts = []
    for pdf_path in new_or_modified_pdfs:
        text = extract_text_with_pypdf(pdf_path)
        texts.append(text)
    
    all_documents = []
    
    # Process each PDF and its corresponding text
    for text, pdf_path in zip(texts, new_or_modified_pdfs):
        if not text:
            print(f"⚠️ Skipping {os.path.basename(pdf_path)} - no text extracted")
            continue
            
        # Load metadata for the PDF
        metadata = load_metadata_for_pdf(pdf_path)
        
        # Create document metadata
        doc_metadata = {
            "source": pdf_path,
            "title": metadata.get('title', os.path.basename(pdf_path)),
            "url": metadata.get('url', ''),
            "authors": metadata.get('authors', ''),
            "year": metadata.get('year', ''),
            "citations": metadata.get('citations', ''),
            "venue": metadata.get('venue', ''),
            "is_full_text": True
        }
        
        # Split text into chunks
        print(f"🔍 Splitting {os.path.basename(pdf_path)} into chunks...")
        # log_rag_operation(f"🔍 Splitting {os.path.basename(pdf_path)} into chunks...")
        
        if structure_aware:
            chunks = split_text_with_structure_awareness(
                text, 
                metadata=doc_metadata,
                chunk_size=chunk_size, 
                chunk_overlap=chunk_overlap
            )
            print(f"📊 Created {len(chunks)} structure-aware chunks")
        else:
            chunks = split_text_into_chunks(
                text, 
                metadata=doc_metadata,
                chunk_size=chunk_size, 
                chunk_overlap=chunk_overlap,
                filter_references=True
            )
            print(f"📊 Created {len(chunks)} chunks with reference filtering")
        
        # Save chunks for this PDF
        pdf_basename = os.path.splitext(os.path.basename(pdf_path))[0]
        output_path = os.path.join(output_dir, f"{pdf_basename}_chunks.json")
        
        # Convert Document objects to dictionaries for saving
        chunk_dicts = [
            {
                "page_content": chunk.page_content,
                "metadata": chunk.metadata
            }
            for chunk in chunks
        ]
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(chunk_dicts, f, indent=2)
            
        print(f"✅ Saved {len(chunks)} chunks to {output_path}")
        all_documents.extend(chunks)
        
        # Update processed PDFs log for this file
        file_stat = os.stat(pdf_path)
        pdf_basename = os.path.basename(pdf_path)
        
        processed_pdfs[pdf_basename] = {
            'size': file_stat.st_size,
            'mtime': file_stat.st_mtime,
            'chunks': len(chunks),
            'processed_time': time.time(),
            'output_path': output_path
        }
        
    # Process abstract-only files
    for abstract_path in new_abstract_files:
        try:
            with open(abstract_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            # Skip if not an abstract-only file (additional check)
            if not metadata.get('is_abstract_only', False):
                continue
                
            title = metadata.get('title', os.path.basename(abstract_path))
            abstract = metadata.get('abstract', '')
            
            if not abstract:
                print(f"⚠️ Skipping {os.path.basename(abstract_path)} - no abstract available")
                continue
                
            # Create formatted abstract text
            abstract_text = f"TITLE: {title}\n\n"
            if metadata.get('authors'):
                abstract_text += f"AUTHORS: {metadata.get('authors')}\n\n"
            if metadata.get('year'):
                abstract_text += f"YEAR: {metadata.get('year')}\n\n"
            if metadata.get('venue'):
                abstract_text += f"VENUE: {metadata.get('venue')}\n\n"
            abstract_text += f"ABSTRACT:\n{abstract}\n\n"
            abstract_text += "[FULL TEXT NOT AVAILABLE]"
            
            # Create document metadata
            doc_metadata = {
                "source": abstract_path,
                "title": title,
                "url": metadata.get('url', ''),
                "authors": metadata.get('authors', ''),
                "year": metadata.get('year', ''),
                "citations": metadata.get('citations', ''),
                "venue": metadata.get('venue', ''),
                "is_abstract_only": True,
                "is_full_text": False
            }
            
            # Create a single chunk for the abstract
            chunk = Document(
                page_content=abstract_text,
                metadata=doc_metadata
            )
            
            # Save the abstract chunk
            abstract_basename = os.path.splitext(os.path.basename(abstract_path))[0]
            output_path = os.path.join(output_dir, f"{abstract_basename}_chunks.json")
            
            # Convert Document object to dictionary for saving
            chunk_dict = {
                "page_content": chunk.page_content,
                "metadata": chunk.metadata
            }
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump([chunk_dict], f, indent=2)  # Note: list with single item
                
            print(f"✅ Saved abstract-only chunk to {output_path}")
            all_documents.append(chunk)
            
            # Update processed abstracts log
            file_stat = os.stat(abstract_path)
            abstract_basename = os.path.basename(abstract_path)
            
            processed_pdfs[abstract_basename] = {
                'size': file_stat.st_size,
                'mtime': file_stat.st_mtime,
                'chunks': 1,  # Always 1 chunk for abstract-only
                'processed_time': time.time(),
                'output_path': output_path,
                'is_abstract_only': True
            }
            
        except Exception as e:
            print(f"❌ Error processing abstract file {abstract_path}: {e}")
    
    # Save updated processed PDFs log
    try:
        with open(processed_log_path, 'w', encoding='utf-8') as f:
            json.dump(processed_pdfs, f, indent=2)
        print(f"✅ Updated processed PDFs log at {processed_log_path}")
    except Exception as e:
        print(f"⚠️ Error saving processed PDFs log: {e}")
    
    # Only update the summary if we processed new files
    if all_documents:
        # Save summary of all chunks
        summary_path = os.path.join(output_dir, "all_chunks_summary.json")
        
        # Try to load existing summary if it exists
        existing_summary = {
            "total_documents": 0,
            "papers_processed": 0,
            "abstracts_processed": 0,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "document_sources": []
        }
        
        if os.path.exists(summary_path):
            try:
                with open(summary_path, 'r', encoding='utf-8') as f:
                    existing_summary = json.load(f)
            except Exception as e:
                print(f"⚠️ Error loading existing summary: {e}")
        
        # Update summary with new documents
        summary = {
            "total_documents": existing_summary.get("total_documents", 0) + len(all_documents),
            "papers_processed": existing_summary.get("papers_processed", 0) + len(new_or_modified_pdfs),
            "abstracts_processed": existing_summary.get("abstracts_processed", 0) + len(new_abstract_files),
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "document_sources": existing_summary.get("document_sources", []) + 
                              [pdf_path for pdf_path in new_or_modified_pdfs] +
                              [abstract_path for abstract_path in new_abstract_files]
        }
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2)
            
        print(f"\n📊 Processing summary:")
        print(f"• New papers processed: {len(new_or_modified_pdfs)}")
        print(f"• New abstract-only files processed: {len(new_abstract_files)}")
        print(f"• New chunks created: {len(all_documents)}")
        print(f"• Total papers processed (including previous runs): {summary['papers_processed']}")
        print(f"• Total abstract-only processed: {summary['abstracts_processed']}")
        print(f"• Total chunks: {summary['total_documents']}")
        print(f"• Summary saved to: {summary_path}")
    
    return all_documents

def load_processed_chunks(processed_dir="processed_chunks"):
    """
    Load all processed chunks from the processed directory.
    
    Args:
        processed_dir (str): Directory containing processed chunks
        
    Returns:
        list: List of Document objects
    """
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

if __name__ == "__main__":
    # Process papers
    pdf_dir = "downloaded_papers"
    output_dir = "processed_chunks"
    
    # Adjust chunk size and overlap as needed
    chunk_size = 1000  # Approximately 1000 tokens per chunk
    chunk_overlap = 200  # 200 tokens overlap between chunks
    
    # Check if summary file exists and print its contents
    summary_path = os.path.join(pdf_dir, "download_summary.json")
    if os.path.exists(summary_path):
        print(f"✅ Found download summary at: {summary_path}")
        try:
            with open(summary_path, 'r', encoding='utf-8') as f:
                summary = json.load(f)
                print(f"Summary contains info for {len(summary)} papers")
        except Exception as e:
            print(f"❌ Error reading summary file: {e}")
    else:
        print(f"❌ Warning: download_summary.json not found in {pdf_dir}")
        print(f"   Make sure to run download_papers.py first!")
    
    # List all JSON files in the directory (these should be metadata files)
    json_files = [f for f in os.listdir(pdf_dir) if f.endswith(".json") and f != "download_summary.json"]
    if json_files:
        print(f"✅ Found {len(json_files)} metadata JSON files in {pdf_dir}")
    else:
        print(f"❌ Warning: No metadata JSON files found in {pdf_dir}")
    
    # Process papers
    documents = process_papers_with_metadata(
        pdf_dir=pdf_dir,
        output_dir=output_dir,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )
    
    # Example of loading the processed chunks
    # loaded_documents = load_processed_chunks(output_dir)