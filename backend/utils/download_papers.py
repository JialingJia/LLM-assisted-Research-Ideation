import os
import json
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from utils.logging import log_rag_operation

MAX_PDF_BYTES = 30_000_000
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept": "application/pdf,text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
# Some publishers answer 406 to the headers above
FALLBACK_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Safari/605.1.15",
    "Accept": "*/*"
}

def fetch_pdf(url, deadline, headers=HEADERS):
    """Return the PDF's bytes. Raises ValueError if it isn't worth waiting for or isn't a PDF."""
    with requests.get(url, stream=True, timeout=10, headers=headers) as response:
        response.raise_for_status()
        if int(response.headers.get("Content-Length") or 0) > MAX_PDF_BYTES:
            raise ValueError("file is too large")
        content = b""
        for part in response.iter_content(chunk_size=65536):
            content += part
            # Publishers often answer with a web page instead of the PDF
            if len(content) >= 1024 and b"%PDF" not in content[:1024]:
                raise ValueError("not a PDF")
            if len(content) > MAX_PDF_BYTES:
                raise ValueError("file is too large")
            if time.monotonic() > deadline:
                raise ValueError("download took too long")
    if b"%PDF" not in content[:1024]:
        raise ValueError("not a PDF")
    return content

def download_pdf(url, filepath, time_limit=60):
    """Download a PDF to filepath, retrying once on connection problems. Returns whether it worked."""
    deadline = time.monotonic() + time_limit
    headers = HEADERS
    for _ in range(2):
        try:
            content = fetch_pdf(url, deadline, headers)
            with open(filepath, "wb") as pdf_file:
                pdf_file.write(content)
            print(f"✅ Downloaded: {filepath}")
            return True
        except requests.exceptions.HTTPError as e:
            print(f"❌ HTTP error {e.response.status_code} for {url}")
            if e.response.status_code == 406:
                headers = FALLBACK_HEADERS
            elif e.response.status_code < 500 and e.response.status_code != 429:
                break
        except requests.exceptions.RequestException as e:
            print(f"⚠️ {type(e).__name__} while downloading {url}")
        except ValueError as e:
            print(f"❌ {url}: {e}")
            break
        if time.monotonic() > deadline:
            break
        time.sleep(1)
    return False

def is_saved(path):
    """
    Whether the paper at this path (without extension) was downloaded before. Its PDF is
    deleted once it is split into chunks; the .json with its details stays.
    """
    return os.path.exists(path + ".json") or os.path.exists(path + ".pdf")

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

def download_papers_with_metadata(paper_list, save_dir="downloaded_papers", time_limit=60):
    """
    Download papers and their metadata, several at once, skipping ones already downloaded.
    A paper whose PDF can't be downloaded is saved as an abstract-only record.
    
    Args:
        paper_list (list): List of dictionaries containing paper information
        save_dir (str): Directory to save the papers in
        time_limit (int): Seconds to wait for each PDF
        
    Returns:
        tuple: (records of all papers, including earlier ones; number of papers added now)
    """
    os.makedirs(save_dir, exist_ok=True)
    existing_papers, all_records = get_existing_papers(save_dir)
    
    todo = []
    used_names = set()
    for i, paper in enumerate(paper_list):
        # Search results carry this text when there is no abstract; don't store it as content
        abstract = paper.get('Abstract') or ''
        if abstract == "Abstract not available":
            abstract = ''
        url = paper.get('URL') or ''
        if not url and not abstract:
            log_rag_operation(f"Skipping paper {i+1}/{len(paper_list)}: No URL or Abstract provided", level='WARNING')
            continue
        
        metadata = {
            "title": paper.get('Title', f'Unknown_Paper_{i}'),
            "url": url,
            "authors": paper.get('Authors', ''),
            "year": paper.get('Year', ''),
            "citations": paper.get('Citations', ''),
            "venue": paper.get('Venue', ''),
            "abstract": abstract
        }
        key = f"{metadata['title']}|{metadata['authors']}|{metadata['year']}".lower()
        existing = existing_papers.get(key) or (url and existing_papers.get(url.lower()))
        if existing and is_saved(os.path.splitext(existing.get('file_path', ''))[0]):
            print(f"Already downloaded: '{metadata['title']}'")
            continue
        
        # Don't overwrite another paper with the same title
        base = os.path.splitext(create_simple_filename(metadata['title'], i))[0]
        name, n = base, 0
        while name in used_names or is_saved(os.path.join(save_dir, name)):
            n += 1
            name = f"{base}_{n}"
        used_names.add(name)
        todo.append((os.path.join(save_dir, name), metadata))
    
    def download(item):
        path, metadata = item
        if metadata["url"]:
            log_rag_operation(f"Downloading: {metadata['title']}")
            if download_pdf(metadata["url"], path + ".pdf", time_limit):
                with open(path + ".json", 'w', encoding='utf-8') as f:
                    json.dump(metadata, f, indent=4)
                return {"file_path": path + ".pdf", "metadata": metadata}
        if not metadata["abstract"]:
            print(f"❌ No PDF or abstract available: {metadata['title']}")
            return None
        log_rag_operation(f"ℹ️ No PDF available, using the abstract: {metadata['title']}", level='WARNING')
        metadata = {**metadata, "is_abstract_only": True}
        with open(path + "_abstract_only.json", 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=4)
        return {"file_path": path + "_abstract_only.json", "metadata": metadata}
    
    with ThreadPoolExecutor(6) as pool:
        added = [record for record in pool.map(download, todo) if record]
    
    known_paths = {record.get('file_path') for record in all_records}
    all_records += [record for record in added if record['file_path'] not in known_paths]
    with open(os.path.join(save_dir, "download_summary.json"), 'w', encoding='utf-8') as f:
        json.dump(all_records, f, indent=4)
    
    print(f"Downloaded {len(added)} new papers, {len(all_records)} in total")
    return all_records, len(added)
