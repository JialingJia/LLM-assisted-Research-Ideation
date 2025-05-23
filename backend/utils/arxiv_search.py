import requests
import xml.etree.ElementTree as ET
import time
from typing import List, Dict, Any, Optional
from datetime import datetime

class ArXivSearch:
    """
    A class to search for academic papers using the arXiv API.
    """
    
    def __init__(self):
        """
        Initialize the ArXivSearch.
        arXiv API doesn't require an API key but does have rate limits.
        """
        self.base_url = "http://export.arxiv.org/api/query"
        self.ns = {'atom': 'http://www.w3.org/2005/Atom',
                  'arxiv': 'http://arxiv.org/schemas/atom'}
    
    def search_papers(self, query: str, limit: int = 10, 
                      sort_by: str = "relevance", year: Optional[int] = None,
                      category: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search for papers based on a query string.
        
        Args:
            query: Search query
            limit: Maximum number of results to return
            sort_by: Sort order ('relevance', 'lastUpdatedDate', 'submittedDate')
            year: Filter by publication year
            category: Filter by arXiv category (e.g., 'cs.AI', 'physics.gen-ph')
            
        Returns:
            List of paper dictionaries with metadata
        """
        search_query = query
        
        # Add year filter if specified
        if year:
            search_query += f" AND submittedDate:[{year}0101 TO {year}1231]"
            
        # Add category filter if specified
        if category:
            search_query += f" AND cat:{category}"
            
        # Map sort options to arXiv parameters
        sort_options = {
            "relevance": "relevance",
            "lastUpdatedDate": "lastUpdatedDate",
            "submittedDate": "submittedDate"
        }
        
        sort_param = sort_options.get(sort_by, "relevance")
        
        params = {
            "search_query": search_query,
            "max_results": limit,
            "sortBy": sort_param,
            "sortOrder": "descending"
        }
        
        try:
            response = requests.get(self.base_url, params=params)
            response.raise_for_status()
            
            # Parse XML response
            root = ET.fromstring(response.content)
            
            # Extract paper data
            papers = []
            for entry in root.findall('.//atom:entry', self.ns):
                paper_data = self._parse_entry(entry)
                papers.append(paper_data)
                
            return papers
        except requests.exceptions.RequestException as e:
            print(f"Error during API request: {e}")
            if hasattr(e.response, 'status_code') and e.response.status_code == 429:
                print("Rate limit exceeded, retrying after 3 seconds...")
                time.sleep(3)
                return self.search_papers(query, limit, sort_by, year, category)
            return []
    
    def _parse_entry(self, entry) -> Dict[str, Any]:
        """
        Parse an arXiv API entry into a structured paper dictionary.
        """
        # Extract basic metadata
        paper_id = entry.find('./atom:id', self.ns).text.split('/')[-1]
        title = entry.find('./atom:title', self.ns).text.strip().replace('\n', ' ')
        abstract = entry.find('./atom:summary', self.ns).text.strip().replace('\n', ' ')
        
        # Extract authors
        authors = []
        for author in entry.findall('./atom:author', self.ns):
            name = author.find('./atom:name', self.ns).text
            authors.append({"name": name})
        
        # Extract publication date and format it to get year
        published = entry.find('./atom:published', self.ns).text
        year = datetime.strptime(published, "%Y-%m-%dT%H:%M:%SZ").year
        
        # Extract categories/tags
        categories = []
        primary_category = entry.find('./arxiv:primary_category', self.ns)
        if primary_category is not None:
            categories.append(primary_category.get('term'))
        
        for category in entry.findall('./atom:category', self.ns):
            cat_term = category.get('term')
            if cat_term not in categories:  # Avoid duplicates
                categories.append(cat_term)
        
        # Extract PDF link
        pdf_url = None
        for link in entry.findall('./atom:link', self.ns):
            if link.get('title') == 'pdf':
                pdf_url = link.get('href')
                break
        
        # Construct the paper dictionary
        paper = {
            "paperId": paper_id,
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "year": year,
            "venue": "arXiv",
            "url": entry.find('./atom:id', self.ns).text,
            "citationCount": 0,  # arXiv API doesn't provide citation data
            "openAccessPdf": {"url": pdf_url} if pdf_url else None,
            "categories": categories
        }
        
        return paper
    
    def search_with_seed_papers(self, query: Optional[str] = None, 
                              seed_paper_ids: Optional[List[str]] = None, 
                              limit: int = 10, year: Optional[int] = None,
                              category: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search for papers based on a query or similar to seed papers.
        
        Note: arXiv doesn't have a direct "similar papers" API like Semantic Scholar,
        so we use alternative approaches for seed papers.
        """
        if not query and not seed_paper_ids:
            print("Provide either a query or seed paper IDs for search.")
            return []
        
        all_papers = []
        if query:
            all_papers.extend(self.search_papers(query, limit=limit, year=year, category=category))
        
        if seed_paper_ids:
            for paper_id in seed_paper_ids:
                # For each seed paper, we'll get the paper details and use its title/category 
                # to find related papers
                paper_details = self.get_paper_by_id(paper_id)
                if paper_details:
                    # Extract primary category of the seed paper
                    if paper_details.get("categories"):
                        seed_category = paper_details["categories"][0]
                        # Search for papers in the same category
                        related_papers = self.search_papers(
                            f'"{paper_details["title"]}"', 
                            limit=max(5, limit//len(seed_paper_ids)),
                            category=seed_category
                        )
                        all_papers.extend(related_papers)
        
        # Remove duplicates based on paper ID
        unique_papers = {paper.get('paperId', f'no_id_{i}'): paper 
                       for i, paper in enumerate(all_papers)}.values()
        
        # Sort by date (since arXiv doesn't provide citation counts)
        sorted_papers = sorted(unique_papers, 
                             key=lambda paper: paper.get('year', 0), 
                             reverse=True)
        
        # Return the top 'limit' papers
        return list(sorted_papers)[:limit]
    
    def get_paper_by_id(self, paper_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a paper by its arXiv ID.
        """
        # Format the ID properly if it contains version info
        if 'v' in paper_id:
            query_id = paper_id  # Already has version
        else:
            query_id = paper_id  # No version specified
        
        params = {
            "id_list": query_id,
            "max_results": 1
        }
        
        try:
            response = requests.get(self.base_url, params=params)
            response.raise_for_status()
            
            # Parse XML response
            root = ET.fromstring(response.content)
            
            # Extract paper data
            entries = root.findall('.//atom:entry', self.ns)
            if entries:
                return self._parse_entry(entries[0])
            else:
                print(f"No paper found with ID: {paper_id}")
                return None
        except requests.exceptions.RequestException as e:
            print(f"Error retrieving paper {paper_id}: {e}")
            return None
    
    def format_results(self, papers: List[Dict[str, Any]], 
                       detailed: bool = False) -> List[Dict[str, Any]]:
        """
        Format the results in a more readable way, matching Semantic Scholar format.
        """
        formatted_papers = []
        
        for paper in papers:
            authors = [author.get("name", "") for author in paper.get("authors", [])]
            pdf_url = paper.get("openAccessPdf", {}) or {}
            
            # Get the PDF URL
            pdf_link = ""
            if isinstance(pdf_url, dict) and "url" in pdf_url:
                pdf_link = pdf_url["url"]
            
            formatted_paper = {
                # "Id": paper.get("paperId", ""),
                "Title": paper.get("title", "No title available"),
                "Authors": ", ".join(authors) if authors else "No authors available",
                "Year": paper.get("year", "Unknown year"),
                "Citations": paper.get("citationCount", 0),
                "Venue": paper.get("venue", "Unknown venue"),
                "URL": pdf_link if pdf_link else paper.get("url", ""),
                "Categories": ", ".join(paper.get("categories", [])),
                "Abstract": paper.get("abstract", "Abstract not available")
            }
            formatted_papers.append(formatted_paper)
            
        return formatted_papers
    
    def print_results(self, formatted_papers: List[Dict[str, Any]]):
        """
        Print the formatted results in a readable way.
        """
        if not formatted_papers:
            print("No papers found.")
            return
        
        for i, paper in enumerate(formatted_papers, 1):
            print(f"\n===== Paper {i} =====")
            print(f"Title: {paper['Title']}")
            print(f"Authors: {paper['Authors']}")
            print(f"Year: {paper['Year']}")
            if paper.get("Citations", 0) > 0:
                print(f"Citations: {paper['Citations']}")
            print(f"Venue: {paper['Venue']}")
            if "Categories" in paper:
                print(f"Categories: {paper['Categories']}")
            if "Abstract" in paper:
                print(f"\nAbstract: {paper['Abstract']}")
            if paper["URL"]:
                print(f"\nURL: {paper['URL']}")
            print("=" * 20)
            


# Example usage if script is run directly
if __name__ == "__main__":
    search = ArXivSearch()
    query = "quantum machine learning"
    papers = search.search_papers(query, limit=5)
    formatted_papers = search.format_results(papers, detailed=True)
    search.print_results(formatted_papers)