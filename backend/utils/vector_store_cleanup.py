import os
import re
import json
from typing import Dict, List, Tuple, Optional, Set
from langchain_core.documents import Document
from langchain_chroma import Chroma
import numpy as np
from tqdm import tqdm

def identify_duplicate_chunks(vector_store, similarity_threshold=0.95, batch_size=100):
    """
    Identify duplicate chunks in the vector store based on content similarity.
    
    Args:
        vector_store: The Chroma vector store
        similarity_threshold: Threshold for considering chunks as duplicates (0.0 to 1.0)
        batch_size: Batch size for processing
        
    Returns:
        A list of document IDs to remove
    """
    print(f"🔍 Scanning for duplicate chunks (similarity threshold: {similarity_threshold})...")
    
    # Get all documents and their embeddings
    all_docs = vector_store.get(include=["embeddings", "documents", "metadatas"])
    all_ids = all_docs["ids"]
    all_embeddings = all_docs["embeddings"]
    all_documents = all_docs["documents"]
    all_metadatas = all_docs["metadatas"]
    
    total_docs = len(all_ids)
    print(f"📊 Total documents in store: {total_docs}")
    
    # Track duplicates
    duplicates_to_remove = set()
    
    # Process in batches to avoid memory issues
    for i in tqdm(range(0, total_docs, batch_size), desc="Processing batches"):
        batch_end = min(i + batch_size, total_docs)
        
        # Get this batch's embeddings
        batch_embeddings = np.array(all_embeddings[i:batch_end])
        
        # Calculate similarities with all other documents
        # Using dot product for cosine similarity since embeddings are normalized
        similarities = np.dot(batch_embeddings, np.array(all_embeddings).T)
        
        # For each document in the batch
        for j in range(batch_end - i):
            doc_idx = i + j
            doc_id = all_ids[doc_idx]
            
            # Skip if already marked for removal
            if doc_id in duplicates_to_remove:
                continue
                
            # Find documents with similarity above threshold
            similar_indices = np.where(similarities[j] > similarity_threshold)[0]
            
            # Remove self-similarity
            similar_indices = [idx for idx in similar_indices if idx != doc_idx]
            
            # Mark duplicates for removal
            for similar_idx in similar_indices:
                # If the content is very similar
                if similar_idx > doc_idx:  # Avoid double counting
                    similar_id = all_ids[similar_idx]
                    
                    # Check if the documents have the same citation ID or are from same source
                    doc_citation_id = all_metadatas[doc_idx].get('citation_id')
                    similar_citation_id = all_metadatas[similar_idx].get('citation_id')
                    
                    doc_source = all_metadatas[doc_idx].get('source', '')
                    similar_source = all_metadatas[similar_idx].get('source', '')
                    
                    # Only mark as duplicate if from same document or with same citation ID
                    if (doc_citation_id and doc_citation_id == similar_citation_id) or \
                       (doc_source and doc_source == similar_source):
                        duplicates_to_remove.add(similar_id)
    
    duplicates_list = list(duplicates_to_remove)
    print(f"🧹 Found {len(duplicates_list)} duplicate chunks that can be removed")
    
    return duplicates_list


def identify_metadata_duplicates(vector_store):
    """
    Identify documents with identical metadata that should be consolidated.
    Particularly useful for finding chunks with the same citation ID.
    
    Args:
        vector_store: The Chroma vector store
        
    Returns:
        A list of document IDs to remove (keeping one document per unique metadata set)
    """
    print(f"🔍 Scanning for metadata-based duplicates...")
    
    # Get all documents and their metadata
    all_docs = vector_store.get(include=["documents", "metadatas"])
    all_ids = all_docs["ids"]
    all_metadatas = all_docs["metadatas"]
    all_documents = all_docs["documents"]
    
    total_docs = len(all_ids)
    print(f"📊 Total documents in store: {total_docs}")
    
    # Track unique citation IDs and their documents
    citation_id_map = {}
    source_content_map = {}
    duplicates_to_remove = set()
    
    # Find documents with identical citation IDs
    for i, (doc_id, metadata, content) in enumerate(zip(all_ids, all_metadatas, all_documents)):
        citation_id = metadata.get('citation_id')
        
        if citation_id:
            # If we haven't seen this citation ID before, record it
            if citation_id not in citation_id_map:
                citation_id_map[citation_id] = []
            
            # Add this document to the list for this citation ID
            citation_id_map[citation_id].append((doc_id, len(content)))
        
        # Additionally, identify exact content duplicates from the same source
        source = metadata.get('source', '')
        if source:
            content_hash = hash(content)
            key = f"{source}_{content_hash}"
            
            if key not in source_content_map:
                source_content_map[key] = []
            
            source_content_map[key].append(doc_id)
    
    # Find duplicates based on citation ID
    for citation_id, docs in citation_id_map.items():
        if len(docs) > 1:
            # Sort by content length (descending) to keep the most informative chunk
            docs.sort(key=lambda x: x[1], reverse=True)
            
            # Keep the longest document, mark others for removal
            for doc_id, _ in docs[1:]:
                duplicates_to_remove.add(doc_id)
    
    # Find duplicates based on source and content
    for key, docs in source_content_map.items():
        if len(docs) > 1:
            # Keep the first document, mark others for removal
            for doc_id in docs[1:]:
                duplicates_to_remove.add(doc_id)
    
    duplicates_list = list(duplicates_to_remove)
    print(f"🧹 Found {len(duplicates_list)} metadata-based duplicates that can be removed")
    
    return duplicates_list


def remove_duplicates(vector_store, duplicate_ids):
    """
    Remove duplicate documents from the vector store.
    
    Args:
        vector_store: The Chroma vector store
        duplicate_ids: List of document IDs to remove
        
    Returns:
        The updated vector store
    """
    if not duplicate_ids:
        print("✅ No duplicates to remove")
        return vector_store
    
    print(f"🧹 Removing {len(duplicate_ids)} duplicate documents...")
    
    try:
        # Remove documents in batches to avoid overwhelming the store
        batch_size = 100
        for i in range(0, len(duplicate_ids), batch_size):
            batch = duplicate_ids[i:i+batch_size]
            vector_store._collection.delete(
                ids=batch
            )
            print(f"✅ Removed batch {i//batch_size + 1}/{(len(duplicate_ids)-1)//batch_size + 1}")
        
        # Persist if supported
        if hasattr(vector_store, "persist") and callable(getattr(vector_store, "persist")):
            vector_store.persist()
            print("✅ Changes persisted to disk")
        
        print(f"✅ Successfully removed {len(duplicate_ids)} duplicate documents")
        return vector_store
        
    except Exception as e:
        print(f"❌ Error removing duplicates: {e}")
        raise


def cleanup_vector_store(vector_store, similarity_threshold=0.95, content_check=True, metadata_check=True):
    """
    Comprehensive cleanup of a vector store by removing duplicates.
    
    Args:
        vector_store: The Chroma vector store to clean
        similarity_threshold: Threshold for content similarity (0.0 to 1.0)
        content_check: Whether to check for content-based duplicates
        metadata_check: Whether to check for metadata-based duplicates
        
    Returns:
        The cleaned vector store and statistics about the cleanup
    """
    print("🧹 Starting vector store cleanup...")
    
    # Get initial count
    initial_count = len(vector_store.get()["ids"])
    print(f"📊 Initial document count: {initial_count}")
    
    duplicates_to_remove = set()
    
    # Check for content-based duplicates
    if content_check:
        content_duplicates = identify_duplicate_chunks(
            vector_store, 
            similarity_threshold=similarity_threshold
        )
        duplicates_to_remove.update(content_duplicates)
    
    # Check for metadata-based duplicates
    if metadata_check:
        metadata_duplicates = identify_metadata_duplicates(vector_store)
        duplicates_to_remove.update(metadata_duplicates)
    
    # Remove all duplicates
    duplicates_list = list(duplicates_to_remove)
    print(f"🧹 Total duplicates identified: {len(duplicates_list)}")
    
    vector_store = remove_duplicates(vector_store, duplicates_list)
    
    # Get final count
    final_count = len(vector_store.get()["ids"])
    print(f"📊 Final document count: {final_count}")
    print(f"📈 Reduction: {initial_count - final_count} documents ({((initial_count - final_count) / initial_count * 100):.1f}%)")
    
    stats = {
        "initial_count": initial_count,
        "final_count": final_count,
        "duplicates_removed": initial_count - final_count,
        "reduction_percentage": ((initial_count - final_count) / initial_count * 100)
    }
    
    return vector_store, stats


def consolidate_chunks(vector_store, metadata_key='citation_id', max_chunk_length=1000):
    """
    Consolidate small chunks from the same source into larger chunks.
    
    Args:
        vector_store: The Chroma vector store
        metadata_key: Key to group chunks by (e.g., 'citation_id', 'source')
        max_chunk_length: Maximum length for consolidated chunks
        
    Returns:
        The updated vector store
    """
    print(f"🔄 Consolidating small chunks by {metadata_key}...")
    
    # Get all documents
    all_docs = vector_store.get()
    all_ids = all_docs["ids"]
    all_documents = all_docs["documents"]
    all_metadatas = all_docs["metadatas"]
    
    # Group documents by the specified metadata key
    groups = {}
    for i, (doc_id, content, metadata) in enumerate(zip(all_ids, all_documents, all_metadatas)):
        key_value = metadata.get(metadata_key)
        
        if not key_value:
            continue
            
        if key_value not in groups:
            groups[key_value] = []
            
        groups[key_value].append((doc_id, content, metadata))
    
    # Identify small chunks to remove and consolidated chunks to add
    small_chunks_to_remove = []
    consolidated_chunks = []
    
    for key_value, docs in groups.items():
        # Skip if only one document
        if len(docs) <= 1:
            continue
            
        # Sort by any position/sequence info if available, or by content length
        if all('chunk_index' in doc[2] for doc in docs):
            docs.sort(key=lambda x: x[2].get('chunk_index', 0))
        else:
            # Try to infer order from filenames if there's a pattern like '_1', '_2'
            try:
                docs.sort(key=lambda x: int(re.search(r'_(\d+)', x[2].get('source', '')).group(1)))
            except (AttributeError, ValueError):
                # If no ordering is possible, sort by content length
                docs.sort(key=lambda x: len(x[1]))
        
        # Consolidate small chunks
        current_chunk = ""
        current_metadata = docs[0][2].copy()  # Start with metadata from first chunk
        
        for doc_id, content, metadata in docs:
            # If adding this content would exceed max length, save current and start new
            if len(current_chunk) + len(content) > max_chunk_length and current_chunk:
                # Create consolidated chunk
                consolidated_chunks.append(
                    Document(
                        page_content=current_chunk.strip(),
                        metadata=current_metadata
                    )
                )
                
                # Start new chunk
                current_chunk = content
                current_metadata = metadata.copy()
            else:
                # Add to current chunk
                if current_chunk:
                    current_chunk += "\n\n" + content
                else:
                    current_chunk = content
            
            # Mark original chunk for removal
            small_chunks_to_remove.append(doc_id)
        
        # Don't forget the last chunk
        if current_chunk:
            consolidated_chunks.append(
                Document(
                    page_content=current_chunk.strip(),
                    metadata=current_metadata
                )
            )
    
    print(f"🔄 Removing {len(small_chunks_to_remove)} small chunks and adding {len(consolidated_chunks)} consolidated chunks")
    
    # Remove small chunks
    if small_chunks_to_remove:
        vector_store = remove_duplicates(vector_store, small_chunks_to_remove)
    
    # Add consolidated chunks
    if consolidated_chunks:
        # We need to create embeddings for the new chunks
        try:
            # Get embedding function from vector store
            embedding_function = vector_store._embedding_function
            
            # Add documents with metadata
            vector_store.add_documents(consolidated_chunks)
            
            print(f"✅ Added {len(consolidated_chunks)} consolidated chunks")
            
            # Persist if supported
            if hasattr(vector_store, "persist") and callable(getattr(vector_store, "persist")):
                vector_store.persist()
        except Exception as e:
            print(f"❌ Error adding consolidated chunks: {e}")
    
    return vector_store


def get_vector_store_stats(vector_store):
    """
    Get statistics about the vector store.
    
    Args:
        vector_store: The Chroma vector store
        
    Returns:
        Dict with statistics
    """
    # Get all documents
    all_docs = vector_store.get(include=["documents", "metadatas"])
    all_ids = all_docs["ids"]
    all_documents = all_docs["documents"]
    all_metadatas = all_docs["metadatas"]
    
    total_docs = len(all_ids)
    
    # Calculate document length stats
    lengths = [len(doc) for doc in all_documents]
    avg_length = sum(lengths) / total_docs if total_docs else 0
    
    # Count by citation ID and source
    citation_id_counts = {}
    source_counts = {}
    
    for metadata in all_metadatas:
        # Count by citation ID
        citation_id = metadata.get('citation_id')
        if citation_id:
            citation_id_counts[citation_id] = citation_id_counts.get(citation_id, 0) + 1
        
        # Count by source
        source = metadata.get('source')
        if source:
            source_counts[source] = source_counts.get(source, 0) + 1
    
    stats = {
        "total_documents": total_docs,
        "avg_document_length": avg_length,
        "min_document_length": min(lengths) if lengths else 0,
        "max_document_length": max(lengths) if lengths else 0,
        "unique_citation_ids": len(citation_id_counts),
        "unique_sources": len(source_counts),
        "documents_per_citation_id": {k: v for k, v in citation_id_counts.items() if v > 1},
        "documents_per_source": {k: v for k, v in source_counts.items() if v > 1}
    }
    
    return stats

def identify_unique_papers(vector_store):
    """
    Identify unique papers in the vector store based on base citation ID (without numerical suffixes).
    
    Args:
        vector_store: The Chroma vector store
        
    Returns:
        Dict with statistics about unique papers and a mapping of base citation IDs to document IDs
    """
    print("🔍 Identifying unique papers in the vector store...")
    
    # Get all documents and their metadata
    all_docs = vector_store.get()
    all_ids = all_docs["ids"]
    all_metadatas = all_docs["metadatas"]
    
    # Track unique papers and their chunks
    unique_papers = {}
    paper_to_chunks = {}
    
    for i, (doc_id, metadata) in enumerate(zip(all_ids, all_metadatas)):
        citation_id = metadata.get('citation_id', '')
        
        if not citation_id:
            continue
            
        # Extract the base citation ID by removing _N suffix if present
        base_id = re.sub(r'_\d+$', '', citation_id)
        
        # Track this paper if we haven't seen it before
        if base_id not in unique_papers:
            unique_papers[base_id] = {
                'count': 0,
                'metadata': metadata.copy(),  # Store a sample metadata for this paper
                'source': metadata.get('source', 'Unknown')
            }
            paper_to_chunks[base_id] = []
        
        # Add this chunk to the paper's count and list
        unique_papers[base_id]['count'] += 1
        paper_to_chunks[base_id].append(doc_id)
    
    # Create statistics
    stats = {
        "total_unique_papers": len(unique_papers),
        "total_chunks": sum(paper['count'] for paper in unique_papers.values()),
        "papers_with_chunk_counts": {k: v['count'] for k, v in unique_papers.items()},
        "average_chunks_per_paper": sum(paper['count'] for paper in unique_papers.values()) / len(unique_papers) if unique_papers else 0
    }
    
    print(f"📊 Found {stats['total_unique_papers']} unique papers with a total of {stats['total_chunks']} chunks")
    print(f"📊 Average chunks per paper: {stats['average_chunks_per_paper']:.2f}")
    
    # Show papers with the most chunks
    top_papers = sorted(unique_papers.items(), key=lambda x: x[1]['count'], reverse=True)[:5]
    print("📚 Top papers by chunk count:")
    for base_id, paper_info in top_papers:
        title = paper_info['metadata'].get('title', 'Unknown Title')
        print(f"  - {title}: {paper_info['count']} chunks")
    
    return stats, unique_papers, paper_to_chunks