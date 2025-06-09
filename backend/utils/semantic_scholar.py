import requests
import json
import time
from typing import List, Dict, Any, Optional

class SemanticScholarSearch:
    """
    A class to search for academic papers using the Semantic Scholar API.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the SemanticScholarSearch with an optional API key.
        
        Args:
            api_key: Optional API key for the Semantic Scholar API. Using an API key 
                    increases rate limits and provides access to additional features.
        """
        self.base_url = "https://api.semanticscholar.org/graph/v1"
        self.recommend_url = "https://api.semanticscholar.org/recommendations/v1"
        self.headers = {"Accept": "application/json"}
        
        if api_key:
            self.headers["x-api-key"] = api_key
    
    def search_papers(self, query: str, limit: int = 10, 
                      fields: List[str] = None, year: Optional[int] = None,
                      sort_by: str = "relevance") -> List[Dict[str, Any]]:
        """
        Search for papers based on a query string.
        """
        if fields is None:
            fields = ['paperId', 'title', 'authors', 'abstract', 'year', 
                      'venue', 'url', 'citationCount', 'openAccessPdf', 'externalIds', 'publicationVenue']
        
        endpoint = f"{self.base_url}/paper/search"
        params = {
            "query": query,
            "limit": limit,
            "fields": ",".join(fields),
        }
        
        if year:
            params["year"] = year
        
        params["sort"] = sort_by
        
        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            # print(f"API Response: {response.json()}")  # Debugging output
            data = response.json()
            # print('search:', data)
            return data.get("data", [])
        except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
            print(f"Error during API request: {e}")
            return []

    def search_with_seed_papers(self, query: Optional[str] = None, seed_paper_ids: Optional[List[str]] = None, 
                                limit: int = 10, fields: List[str] = None, year: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Search for papers based on a query or similar to seed papers.
        """
        if not query and not seed_paper_ids:
            print("Provide either a query or seed paper IDs for search.")
            return []
        
        all_papers = []
        if query:
            all_papers.extend(self.search_papers(query, limit=limit, fields=fields, year=year))
        if seed_paper_ids:
            for paper_id in seed_paper_ids:
                # print('recommendation:', self.get_similar_papers(paper_id, limit=limit, fields=fields))
                all_papers.extend(self.get_influential_papers(paper_id, fields=fields))
        # Remove duplicates based on paper ID
        unique_papers = {paper.get('paperId', f'no_id_{i}'): paper for i, paper in enumerate(all_papers)}.values()

        # Rank papers by citation count, sorting in descending order
        sorted_papers = sorted(unique_papers, key=lambda paper: paper.get('citationCount', 0), reverse=True)
    
        # Return the top 'limit' papers
        return list(sorted_papers)

    def get_references_papers(self, paper_id: str,
                          fields: List[str] = None) -> List[Dict[str, Any]]:
        """
        Get references papers to a specific paper.
        """
        if fields is None:
            fields = ['paperId', 'title', 'authors', 'abstract', 'year', 'isInfluential', 
                      'venue', 'url', 'citationCount', 'openAccessPdf', 'publicationVenue']
        
        endpoint = f"{self.base_url}/paper/DOI:{paper_id}/references"
        params = {
            "fields": ",".join(fields)
        }
        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            # print('influential:', data.get("data", []))
            # return data.get("data", [])

            # Filter papers marked as 'influential' (True)
            reference_papers = []
            for paper in data.get("data", []):  # Iterate over the papers in "data"
                cited_paper = paper.get("citedPaper", {})
                reference_papers.append(cited_paper)
            
            return reference_papers
            
        except requests.exceptions.RequestException as e:
            if response.status_code == 429:
                print("Rate limit exceeded, retrying after 1 second...")
                time.sleep(1)  # Wait for 60 seconds before retrying
                return self.get_references_papers(paper_id, fields=fields)
            else:
                print(f"Error getting influential papers for {paper_id}: {e}")
                return []
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for {paper_id}: {e}")
            return []
        
    def get_influential_papers(self, paper_id: str,
                          fields: List[str] = None) -> List[Dict[str, Any]]:
        """
        Get papers similar to a specific paper.
        """
        if fields is None:
            fields = ['paperId', 'title', 'authors', 'abstract', 'year', 'isInfluential', 
                      'venue', 'url', 'citationCount', 'openAccessPdf', 'publicationVenue']
        
        endpoint = f"{self.base_url}/paper/DOI:{paper_id}/references"
        params = {
            "fields": ",".join(fields)
        }
        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            # print('influential:', data.get("data", []))
            # return data.get("data", [])

            # Filter papers marked as 'influential' (True)
            influential_papers = []
            for paper in data.get("data", []):  # Iterate over the papers in "data"
                if paper.get("isInfluential", True):  # Check if the paper is marked as influential
                    cited_paper = paper.get("citedPaper", {})
                    influential_papers.append(cited_paper)
            
            # print('Influential papers:', influential_papers)
            return influential_papers
            
        except requests.exceptions.RequestException as e:
            if response.status_code == 429:
                print("Rate limit exceeded, retrying after 1 second...")
                time.sleep(1)  # Wait for 60 seconds before retrying
                return self.get_influential_papers(paper_id, fields=fields)
            else:
                print(f"Error getting influential papers for {paper_id}: {e}")
                return []
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for {paper_id}: {e}")
            return []

    def format_results(self, papers: List[Dict[str, Any]], 
                       detailed: bool = False) -> List[Dict[str, Any]]:
        """
        Format the results in a more readable way.
        """
        formatted_papers = []
        
        for paper in papers:
            authors = [author.get("name", "") for author in paper.get("authors", [])]
            # pdf_url_1 = paper.get("openAccessPdf", {}) or {}
            # pdf_url_2 = paper.get("publicationVenue", {}) or {}
            
            pdf_link = ""
            
            # Get the PDF URL
            
            # 1. If no PDF link but we have arXiv ID, create one directly
            external_ids = paper.get("externalIds", {})
            # print(external_ids)
            if "ArXiv" in external_ids:
                arxiv_id = external_ids["ArXiv"]
                pdf_link = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
                    
            # 2. First try openAccessPdf from Semantic Scholar
            if not pdf_link:
                open_access_pdf = paper.get("openAccessPdf", {})
                pdf_link = open_access_pdf["url"]
            
            # 3. User Semantic Scholar link   
            if not pdf_link:
                pdf_link = paper.get("url", "")
            
            formatted_paper = {
                # "Id": paper.get("paperId", ""),
                "Title": paper.get("title", "No title available"),
                "Authors": ", ".join(authors) if authors else "No authors available",
                "Year": paper.get("year", "Unknown year"),
                "Citations": paper.get("citationCount", 0),
                "Venue": paper.get("venue", "Unknown venue"),
                # "URL": pdf_link if pdf_link else paper.get("url", ""),
                "URL": pdf_link,
                "Abstract": paper.get("abstract", "Abstract not available"),
                "arxivId": paper.get("externalIds", {}).get("arxiv") if isinstance(paper.get("externalIds", {}), dict) else None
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
            print(f"Citations: {paper['Citations']}")
            print(f"Venue: {paper['Venue']}")
            if "Abstract" in paper:
                print(f"\nAbstract: {paper['Abstract']}")
            if paper["URL"]:
                print(f"\nURL: {paper['URL']}")
            print("=" * 20)

# Example usage if script is run directly
if __name__ == "__main__":
    search = SemanticScholarSearch()
    query = "machine learning explainability"
    papers = search.search_papers(query, limit=5)
    formatted_papers = search.format_results(papers, detailed=True)
    search.print_results(formatted_papers)
