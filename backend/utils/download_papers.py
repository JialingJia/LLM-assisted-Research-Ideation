import os
import requests
import json
import re
from urllib.parse import urlparse
from time import sleep
from utils.logging import log_rag_operation

def download_pdf(url, save_dir="downloaded_papers", filename=None, retries=3):
    """
    Downloads a PDF from the given URL and saves it in the specified directory.
    Retries up to `retries` times in case of transient failures.
    
    Args:
        url (str): URL to download the PDF from
        save_dir (str): Directory to save the PDF in
        filename (str, optional): Specific filename to use
        retries (int): Number of retry attempts
        
    Returns:
        str or None: Path to the saved file if successful, None otherwise
    """
    if not url:
        print("No URL provided.")
        return None
    
    # Ensure the save directory exists
    os.makedirs(save_dir, exist_ok=True)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept": "application/pdf,text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    
    for attempt in range(retries):
        try:
            response = requests.get(url, stream=True, timeout=10, headers=headers)
            response.raise_for_status()  # Raise an error for HTTP issues (4xx, 5xx)
            
            # Determine filename if not provided
            if not filename:
                # Extract filename from 'Content-Disposition' header if available
                content_disposition = response.headers.get("Content-Disposition", "")
                if "filename=" in content_disposition:
                    filename = content_disposition.split("filename=")[-1].strip().strip('"')
                else:
                    parsed_url = urlparse(url)
                    filename = os.path.basename(parsed_url.path) or "paper.pdf"
                    
                    # If filename is still empty or doesn't have an extension
                    if not filename or not os.path.splitext(filename)[1]:
                        filename = f"paper_{os.path.basename(url.split('/')[-1])}.pdf"
            
            # Always ensure PDF extension regardless of original extension
            if not filename.lower().endswith('.pdf'):
                filename = os.path.splitext(filename)[0] + '.pdf'
                
            filepath = os.path.join(save_dir, filename)
            
            # Save the PDF
            with open(filepath, "wb") as pdf_file:
                for chunk in response.iter_content(chunk_size=1024):
                    pdf_file.write(chunk)
                    
            print(f"✅ Downloaded: {filename} -> {filepath}")
            return filepath  # Return the file path on success
            
        except requests.exceptions.HTTPError as e:
            if response.status_code == 406:
                print(f"❌ 406 Not Acceptable for {url}. Trying again with different headers.")
                # Try with different headers
                headers = {
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Safari/605.1.15",
                    "Accept": "*/*"
                }
            else:
                print(f"❌ HTTP error {response.status_code} for {url}: {e}")
        
        except requests.exceptions.ConnectionError:
            print(f"⚠️ Connection error while downloading {url}. Retrying...")
        
        except requests.exceptions.Timeout:
            print(f"⏳ Timeout while downloading {url}. Retrying...")
        
        except requests.exceptions.RequestException as e:
            print(f"❌ Failed to download {url}: {e}")
            break  # Don't retry for non-recoverable errors
        
        except Exception as e:
            print(f"❌ Unexpected error while downloading {url}: {e}")
            break
        
        if attempt < retries - 1:  # Only sleep if we're going to retry
            sleep(2 ** attempt)  # Exponential backoff
    
    print(f"❌ Failed to download after {retries} attempts: {url}")
    return None

def get_existing_papers(save_dir="downloaded_papers"):
    """
    Load existing papers from the download summary JSON file.
    
    Args:
        save_dir (str): Directory where papers are saved
        
    Returns:
        dict: Dictionary of existing papers keyed by metadata
        list: List of all paper records from the summary file
    """
    summary_path = os.path.join(save_dir, "download_summary.json")
    existing_papers = {}
    all_papers = []
    
    if os.path.exists(summary_path):
        try:
            with open(summary_path, 'r', encoding='utf-8') as f:
                all_papers = json.load(f)
                
                # Create a dictionary for faster lookup
                for item in all_papers:
                    metadata = item.get('metadata', {})
                    title = metadata.get('title', '')
                    authors = metadata.get('authors', '')
                    year = metadata.get('year', '')
                    url = metadata.get('url', '')
                    
                    # Create unique keys for each paper based on different criteria
                    # Key by metadata (title, authors, year)
                    metadata_key = f"{title}|{authors}|{year}".lower()
                    existing_papers[metadata_key] = item
                    
                    # Also key by URL for direct URL matching
                    if url:
                        existing_papers[url.lower()] = item
                    
            print(f"Found {len(all_papers)} existing papers in {save_dir}")
        except Exception as e:
            print(f"Error loading existing paper summary: {e}")
    
    return existing_papers, all_papers

def create_simple_filename(title, index):
    """
    Create a simple filename from title with minimal processing.
    
    Args:
        title (str): Paper title
        index (int): Paper index for fallback naming
        
    Returns:
        str: Simple filename
    """
    if not title or not title.strip():
        return f"paper_{index}.pdf"
    
    # Only replace characters that are truly problematic for filenames
    filename = title.replace('/', '_').replace('\\', '_').replace(':', '_')
    filename = filename.replace('<', '_').replace('>', '_').replace('|', '_')
    filename = filename.replace('?', '_').replace('*', '_').replace('"', '_')
    
    # Limit length if extremely long
    if len(filename) > 150:
        filename = filename[:150]
    
    return f"{filename}.pdf"

def download_papers_with_metadata(paper_list, save_dir="downloaded_papers"):
    """
    Download papers while preserving metadata, with duplicate checking.
    First checks the download summary JSON file to prevent downloading the same file again.
    
    Args:
        paper_list (list): List of dictionaries containing paper information
        save_dir (str): Directory to save the papers in
        
    Returns:
        list: List of dictionaries with file paths and metadata
    """
    # Ensure the save directory exists
    os.makedirs(save_dir, exist_ok=True)
    
    # First, load existing papers from the summary file
    existing_papers, all_recorded_papers = get_existing_papers(save_dir)
    
    new_downloads = []
    skipped_files = []
    abstract_only_files = []
    
    for i, paper in enumerate(paper_list):
        if not paper.get('URL') and not paper.get('Abstract'):
            print(f"Skipping paper {i+1}/{len(paper_list)}: No URL or Abstract provided")
            log_rag_operation(f"Skipping paper {i+1}/{len(paper_list)}: No URL or Abstract provided", level='WARNING')
            continue
            
        title = paper.get('Title', f'Unknown_Paper_{i}')
        authors = paper.get('Authors', '')
        year = paper.get('Year', '')
        url = paper.get('URL', '')
        abstract = paper.get('Abstract', '')
        
        # Create unique keys for duplicate checking
        metadata_key = f"{title}|{authors}|{year}".lower()
        url_key = url.lower() if url else ""
        
        # Check if paper already exists by metadata or exact URL
        existing_entry = existing_papers.get(metadata_key) or (url_key and existing_papers.get(url_key))
        
        if existing_entry:
            file_path = existing_entry.get('file_path', '')
            if os.path.exists(file_path):
                print(f"Skipping {i+1}/{len(paper_list)}: '{title}' already exists at {file_path}")
                skipped_files.append(existing_entry)
                continue
            else:
                print(f"File listed in summary but not found on disk: {file_path}")
                # Will re-download since the file doesn't exist
        
        # Create simple filename based on title
        filename = create_simple_filename(title, i)
        
        # If no URL but has abstract, go straight to abstract-only
        if not url and abstract:
            # Create an abstract-only JSON file
            abstract_filename = os.path.splitext(filename)[0] + "_abstract_only.json"
            abstract_file_path = os.path.join(save_dir, abstract_filename)
            
            # Create metadata for abstract-only file
            metadata = {
                "title": title,
                "url": "",
                "authors": authors,
                "year": year,
                "citations": paper.get('Citations', ''),
                "venue": paper.get('Venue', ''),
                "abstract": abstract,
                "is_abstract_only": True
            }
            
            # Save abstract-only JSON
            with open(abstract_file_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=4)
            
            print(f"ℹ️ No URL provided, created abstract-only file: {abstract_filename}")
            log_rag_operation(f"ℹ️ No URL provided, created abstract-only file: {abstract_filename}", level='WARNING')
            
            # Add to abstract-only files list
            abstract_only_files.append({
                "file_path": abstract_file_path,
                "metadata": metadata
            })
            continue  # Skip to next paper
            
        # If URL exists, try to download
        file_path = None
        if url:
            # Make sure output path is defined before download attempt
            output_file_path = os.path.join(save_dir, filename)
            if os.path.exists(output_file_path):
                # Add a unique suffix to prevent overwriting
                base_name = os.path.splitext(filename)[0]
                counter = 1
                while os.path.exists(os.path.join(save_dir, f"{base_name}_{counter}.pdf")):
                    counter += 1
                filename = f"{base_name}_{counter}.pdf"
            
            print(f"Downloading {i+1}/{len(paper_list)}: {title}")
            log_rag_operation(f"Downloading {i+1}/{len(paper_list)}: {title}")
            file_path = download_pdf(url=url, save_dir=save_dir, filename=filename)
            
        if file_path:
            # PDF download successful - create metadata
            metadata = {
                "title": title,
                "url": url,
                "authors": authors,
                "year": year,
                "citations": paper.get('Citations', ''),
                "venue": paper.get('Venue', ''),
                "abstract": abstract
            }
            
            # Save metadata to JSON file with same base name as the paper
            metadata_path = os.path.splitext(file_path)[0] + ".json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=4)
            print(f"✅ Metadata saved to: {metadata_path}")
            
            # Add file and metadata to downloaded file record
            new_downloads.append({
                "file_path": file_path,
                "metadata": metadata
            })
        elif abstract:
            # PDF download failed but abstract is available - create abstract-only file
            abstract_filename = os.path.splitext(filename)[0] + "_abstract_only.json"
            abstract_file_path = os.path.join(save_dir, abstract_filename)
            
            # Create metadata for abstract-only file
            metadata = {
                "title": title,
                "url": url,
                "authors": authors,
                "year": year,
                "citations": paper.get('Citations', ''),
                "venue": paper.get('Venue', ''),
                "abstract": abstract,
                "is_abstract_only": True
            }
            
            # Save abstract-only JSON
            with open(abstract_file_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=4)
            
            print(f"ℹ️ PDF download failed, saved abstract-only: {abstract_filename}")
            log_rag_operation(f"ℹ️ PDF download failed, saved abstract-only: {abstract_filename}", level='WARNING')
            
            # Add to abstract-only files list
            abstract_only_files.append({
                "file_path": abstract_file_path,
                "metadata": metadata
            })
        else:
            print(f"❌ Failed to download paper and no abstract available: {title}")
    
    # Merge new downloads with previously recorded papers
    # Create a set of existing file paths for fast lookup
    existing_file_paths = {item.get('file_path', '') for item in all_recorded_papers}
    
    # Add all new records (both PDF downloads and abstract-only)
    all_new_records = new_downloads + abstract_only_files
    
    # Add only unique new downloads
    for download in all_new_records:
        if download['file_path'] not in existing_file_paths:
            all_recorded_papers.append(download)
            existing_file_paths.add(download['file_path'])
    
    # Update the summary file with all papers (both existing and new)
    summary_path = os.path.join(save_dir, "download_summary.json")
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(all_recorded_papers, f, indent=4)
    
    message = len(new_downloads) + len(abstract_only_files)
    
    print(f"\nDownload summary:")
    print(f"- {len(new_downloads)} new PDFs downloaded")
    print(f"- {len(abstract_only_files)} abstract-only records created")
    print(f"- {len(skipped_files)} papers already existed")
    print(f"Total papers in summary: {len(all_recorded_papers)}")
    print(f"Summary saved to: {summary_path}")
    
    return all_recorded_papers, message  # Return all files (both existing and new)