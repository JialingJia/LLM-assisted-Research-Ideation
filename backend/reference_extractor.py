import os
import json
import requests
import time
import argparse
from typing import List, Dict, Any, Optional, Tuple, Set
from tqdm import tqdm

# Import your existing modules
from utils.semantic_scholar import SemanticScholarSearch
from utils.arxiv_search import ArXivSearch
from utils.download_papers import download_pdf, download_papers_with_metadata, sanitize_filename

class ReferenceExtractor:
    """
    Class to extract references from academic papers and download them.
    """
    
    def __init__(self, output_dir: str = "downloaded_references", api_key: Optional[str] = None):
        """
        Initialize the ReferenceExtractor with search APIs.
        
        Args:
            output_dir: Directory to save downloaded papers
            api_key: Optional API key for Semantic Scholar
        """
        self.semantic_scholar = SemanticScholarSearch(api_key=api_key)
        self.arxiv_search = ArXivSearch()
        self.output_dir = output_dir
        
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        # Create subdirectories for organization
        self.seed_papers_dir = os.path.join(output_dir, "seed_papers")
        self.reference_papers_dir = os.path.join(output_dir, "reference_papers")
        os.makedirs(self.seed_papers_dir, exist_ok=True)
        os.makedirs(self.reference_papers_dir, exist_ok=True)
        
        # Set to track downloaded papers to avoid duplicates
        self.downloaded_papers = set()
        self.download_counter = 0

    def extract_references_by_doi(self, doi: str) -> List[Dict[str, Any]]:
        """
        Extract all references from a paper identified by DOI.
        
        Args:
            doi: DOI of the paper
            
        Returns:
            List of reference papers
        """
        print(f"🔍 Extracting references for DOI: {doi}")
        
        # Get all references for this paper
        references = self.semantic_scholar.get_references_papers(doi)
        
        if not references:
            print(f"⚠️ No references found for DOI: {doi}")
            return []
            
        print(f"✅ Found {len(references)} references")
        return references
    
    def extract_references_from_multiple_dois(self, dois: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Extract references from multiple papers identified by DOIs.
        
        Args:
            dois: List of DOIs
            
        Returns:
            Dictionary mapping DOIs to their references
        """
        all_references = {}
        
        for doi in dois:
            references = self.extract_references_by_doi(doi)
            all_references[doi] = references
            # Be nice to the API and avoid rate limiting
            time.sleep(1)
            
        return all_references
    
    def download_seed_papers(self, dois: List[str]) -> List[Dict[str, Any]]:
        """
        Download the seed papers themselves identified by DOIs.
        
        Args:
            dois: List of DOIs
            
        Returns:
            List of downloaded seed papers with metadata
        """
        print("\n📚 Downloading seed papers...")
        downloaded_seeds = []
        
        for doi in tqdm(dois, desc="Seed papers"):
            # Convert DOI to paper metadata
            try:
                # Try to get paper details from Semantic Scholar
                endpoint = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
                params = {
                    "fields": "paperId,title,authors,year,venue,url,citationCount,openAccessPdf,abstract"
                }
                headers = {"Accept": "application/json"}
                
                response = requests.get(endpoint, headers=headers, params=params)
                response.raise_for_status()
                paper_data = response.json()
                
                # Format the paper metadata
                authors = [author.get("name", "") for author in paper_data.get("authors", [])]
                pdf_url = paper_data.get("openAccessPdf", {})
                
                pdf_link = ""
                if isinstance(pdf_url, dict) and "url" in pdf_url:
                    pdf_link = pdf_url["url"]
                
                paper_info = {
                    "Title": paper_data.get("title", f"Paper with DOI {doi}"),
                    "Authors": ", ".join(authors) if authors else "Unknown authors",
                    "Year": paper_data.get("year", ""),
                    "Citations": paper_data.get("citationCount", 0),
                    "Venue": paper_data.get("venue", ""),
                    "URL": pdf_link if pdf_link else paper_data.get("url", ""),
                    "DOI": doi,
                    "Abstract": paper_data.get("abstract", "")
                }
                
                # Try to download the paper if URL is available
                if paper_info["URL"]:
                    sanitized_title = sanitize_filename(paper_info["Title"])
                    output_path = download_pdf(
                        url=paper_info["URL"],
                        save_dir=self.seed_papers_dir,
                        filename=f"{sanitized_title}.pdf"
                    )
                    
                    if output_path:
                        paper_info["file_path"] = output_path
                        downloaded_seeds.append(paper_info)
                        
                        # Save metadata to file
                        metadata_path = os.path.splitext(output_path)[0] + ".json"
                        with open(metadata_path, 'w', encoding='utf-8') as f:
                            json.dump(paper_info, f, indent=4)
                            
                        self.download_counter += 1
                    else:
                        print(f"⚠️ Failed to download seed paper: {paper_info['Title']}")
                else:
                    print(f"⚠️ No download URL found for seed paper with DOI: {doi}")
                
            except Exception as e:
                print(f"❌ Error processing seed paper with DOI {doi}: {e}")
                
            # Be nice to the API
            time.sleep(1)
            
        print(f"✅ Downloaded {len(downloaded_seeds)}/{len(dois)} seed papers")
        return downloaded_seeds
    
    def find_pdf_for_reference(self, reference: Dict[str, Any]) -> Dict[str, Any]:
        """
        Find the best PDF URL for a reference, checking multiple sources.
        
        Args:
            reference: Reference paper data
            
        Returns:
            Updated reference data with PDF URL
        """
        # If already has a PDF URL, return as is
        if reference.get("URL") and reference["URL"].endswith(".pdf"):
            return reference
            
        # Try to find the paper with the title on arXiv
        title = reference.get("Title", "")
        if title:
            # Search arXiv by title in quotes for exact match
            arxiv_results = self.arxiv_search.search_papers(f'"{title}"', limit=3)
            arxiv_formatted = self.arxiv_search.format_results(arxiv_results)
            
            # Check if we found a match
            for result in arxiv_formatted:
                # Compare titles (case insensitive)
                if result["Title"].lower() == title.lower():
                    # Update with arXiv URL
                    reference["URL"] = result["URL"]
                    return reference
        
        # If no URL found yet, try Semantic Scholar again with title
        if not reference.get("URL") and title:
            try:
                # Use more fields to get the openAccessPdf
                fields = ['paperId', 'title', 'authors', 'year', 
                         'venue', 'url', 'citationCount', 'openAccessPdf']
                
                semantic_results = self.semantic_scholar.search_papers(
                    title, 
                    limit=3,
                    fields=fields
                )
                
                # Check for direct matches with the paper title
                for result in semantic_results:
                    if result["title"].lower() == title.lower():
                        # First check for openAccessPdf
                        if result.get("openAccessPdf") and isinstance(result["openAccessPdf"], dict):
                            pdf_url = result["openAccessPdf"].get("url")
                            if pdf_url:
                                reference["URL"] = pdf_url
                                return reference
                        
                        # If no openAccessPdf, fall back to regular URL
                        if result.get("url"):
                            reference["URL"] = result["url"]
                            return reference
                
                # If no exact match was found, also check formatted results
                semantic_formatted = self.semantic_scholar.format_results(semantic_results)
                for result in semantic_formatted:
                    if result["Title"].lower() == title.lower():
                        reference["URL"] = result["URL"]
                        return reference
                        
            except Exception as e:
                print(f"⚠️ Error searching for paper '{title}' on Semantic Scholar: {e}")
        
        # Return whatever we have, even if no URL found
        return reference
    
    def download_references(self, references_by_doi: Dict[str, List[Dict[str, Any]]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Download all reference papers, avoiding duplicates.
        
        Args:
            references_by_doi: Dictionary mapping DOIs to their references
            
        Returns:
            Tuple of (successfully downloaded papers, failed papers)
        """
        all_references = []
        
        # Collect all unique references first
        for doi, references in references_by_doi.items():
            formatted_refs = self.semantic_scholar.format_results(references)
            all_references.extend(formatted_refs)
        
        # Remove duplicate references (by title)
        unique_references = {}
        for ref in all_references:
            title = ref.get("Title", "").lower()
            if title and title not in unique_references:
                unique_references[title] = ref
        
        unique_refs_list = list(unique_references.values())
        print(f"\n📚 Found {len(unique_refs_list)} unique references to download")
        
        # Prepare for download
        paper_list = []
        for ref in tqdm(unique_refs_list, desc="Finding PDFs"):
            # Find PDF link if not already available
            ref_with_pdf = self.find_pdf_for_reference(ref)
            paper_list.append(ref_with_pdf)
            # Be nice to APIs
            time.sleep(0.5)
        
        # Download all papers
        downloaded_papers = download_papers_with_metadata(paper_list, save_dir=self.reference_papers_dir)
        
        # Filter for successes and failures
        successes = [p for p in downloaded_papers if "file_path" in p]
        failures = [p for p in paper_list if p["Title"] not in [s["metadata"]["title"] for s in successes]]
        
        print(f"✅ Successfully downloaded {len(successes)}/{len(paper_list)} reference papers")
        print(f"❌ Failed to download {len(failures)} reference papers")
        
        # Save summary of failures
        if failures:
            failure_path = os.path.join(self.output_dir, "failed_downloads.json")
            with open(failure_path, 'w', encoding='utf-8') as f:
                json.dump(failures, f, indent=4)
            print(f"⚠️ List of failed downloads saved to: {failure_path}")
            
        return successes, failures
    
    def process_references(self, dois: List[str]) -> Dict[str, Any]:
        """
        Main function to process DOIs, extract and download references.
        
        Args:
            dois: List of DOIs to process
            
        Returns:
            Summary dictionary with statistics
        """
        # 1. Download the seed papers themselves
        seed_papers = self.download_seed_papers(dois)
        
        # 2. Extract references from all DOIs
        references_by_doi = self.extract_references_from_multiple_dois(dois)
        
        # 3. Download all references
        downloaded_refs, failed_refs = self.download_references(references_by_doi)
        
        # 4. Create summary
        summary = {
            "seed_papers": len(seed_papers),
            "seed_paper_dois": dois,
            "total_references_found": sum(len(refs) for refs in references_by_doi.values()),
            "unique_references": len(downloaded_refs) + len(failed_refs),
            "successfully_downloaded": len(downloaded_refs),
            "failed_downloads": len(failed_refs),
            "seed_papers_dir": self.seed_papers_dir,
            "reference_papers_dir": self.reference_papers_dir,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        
        # Save summary to file
        summary_path = os.path.join(self.output_dir, "extraction_summary.json")
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=4)
            
        print("\n📊 Reference extraction summary:")
        print(f"• Seed papers processed: {summary['seed_papers']}/{len(dois)}")
        print(f"• Total references found: {summary['total_references_found']}")
        print(f"• Unique references: {summary['unique_references']}")
        print(f"• Successfully downloaded: {summary['successfully_downloaded']}")
        print(f"• Failed downloads: {summary['failed_downloads']}")
        print(f"• Summary saved to: {summary_path}")
        
        return summary

def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Extract and download references from academic papers.")
    parser.add_argument("--dois", type=str, nargs="+", help="List of DOIs to process")
    parser.add_argument("--doi_file", type=str, help="File containing DOIs, one per line")
    parser.add_argument("--output_dir", type=str, default="downloaded_references", help="Output directory")
    parser.add_argument("--api_key", type=str, help="Semantic Scholar API key (optional)")
    
    args = parser.parse_args()
    
    # Get DOIs from args or file
    dois = []
    if args.dois:
        dois = args.dois
    elif args.doi_file:
        try:
            with open(args.doi_file, 'r') as f:
                dois = [line.strip() for line in f if line.strip()]
        except Exception as e:
            print(f"❌ Error reading DOI file: {e}")
            return
    else:
        print("❌ Please provide DOIs using --dois or --doi_file")
        return
    
    # Create extractor and process
    extractor = ReferenceExtractor(output_dir=args.output_dir, api_key=args.api_key)
    extractor.process_references(dois)

if __name__ == "__main__":
    main()
