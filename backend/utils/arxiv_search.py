import re
import requests
import xml.etree.ElementTree as ET
import time
from typing import List, Dict, Any, Optional
from datetime import datetime

MAX_ATTEMPTS = 3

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
        
        # arXiv asks for a pause between requests; try again a few times if it is busy
        for attempt in range(MAX_ATTEMPTS):
            try:
                response = requests.get(self.base_url, params=params, timeout=20)
                if response.status_code == 429 and attempt < MAX_ATTEMPTS - 1:
                    print("Rate limit exceeded, retrying after 3 seconds...")
                    time.sleep(3)
                    continue
                response.raise_for_status()
                
                # Parse XML response
                root = ET.fromstring(response.content)
                
                # Extract paper data
                return [self._parse_entry(entry) for entry in root.findall('.//atom:entry', self.ns)]
            except requests.exceptions.RequestException as e:
                print(f"Error during API request: {e}")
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
        
        # Authors usually say here when it is a thesis, and how many pages it has
        comment = entry.findtext('./arxiv:comment', '', self.ns)
        pages = re.search(r'(\d+)\s*(?:pages|pp)\b', comment, re.IGNORECASE)
        is_thesis = bool(re.search(r'\b(thesis|dissertation)\b', f"{title} {comment}", re.IGNORECASE))
        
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
            "categories": categories,
            "isThesis": is_thesis or bool(pages and int(pages.group(1)) > 100)
        }
        
        return paper
    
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
                "Abstract": paper.get("abstract", "Abstract not available"),
                "IsThesis": paper.get("isThesis", False)
            }
            formatted_papers.append(formatted_paper)
            
        return formatted_papers
