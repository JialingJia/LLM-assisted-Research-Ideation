import os
import re
from typing import Any, Dict, List, Optional

import requests

ARXIV_RE = re.compile(
    r"arxiv(?:\.org/(?:abs|pdf)/|\.)(\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z]{2})?/\d{7})", re.IGNORECASE
)


class OpenAlexSearch:
    """Search for academic papers using the OpenAlex API."""

    def __init__(self, api_key: Optional[str] = None):
        self.base_url = "https://api.openalex.org"
        self.api_key = api_key or os.environ.get("OPENALEX_API_KEY")

    def search_papers(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Return the OpenAlex works most relevant to the query."""
        # Characters such as ? * | " are search operators in OpenAlex.
        query = " ".join(re.sub(r"[^\w\s-]", " ", query).split())
        params = {"search": query, "per-page": limit, "filter": "has_abstract:true"}
        if self.api_key:
            params["api_key"] = self.api_key
        try:
            response = requests.get(f"{self.base_url}/works", params=params, timeout=20)
        except requests.exceptions.RequestException as e:
            # Not the full error: it contains the URL, and so the API key.
            print(f"OpenAlex request failed: {type(e).__name__}")
            return []
        if not response.ok:
            print(f"OpenAlex request failed: HTTP {response.status_code}")
            return []
        return response.json().get("results", [])

    @staticmethod
    def _abstract(work: Dict[str, Any]) -> str:
        """Rebuild the abstract from OpenAlex's word -> positions index."""
        index = work.get("abstract_inverted_index") or {}
        words = sorted((pos, word) for word, positions in index.items() for pos in positions)
        return " ".join(word for _, word in words)

    @staticmethod
    def _arxiv_id(work: Dict[str, Any]) -> Optional[str]:
        urls = [work.get("doi")]
        urls += [(loc or {}).get("landing_page_url") for loc in work.get("locations") or []]
        for url in urls:
            match = ARXIV_RE.search(url or "")
            if match:
                return match.group(1)
        return None

    def format_results(self, papers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert OpenAlex works to the paper format used across the app."""
        formatted = []
        for work in papers:
            arxiv_id = self._arxiv_id(work)
            if arxiv_id:
                pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
            else:
                pdf_url = (work.get("best_oa_location") or {}).get("pdf_url") or ""
            location = work.get("primary_location") or {}
            authors = [
                (a.get("author") or {}).get("display_name") or ""
                for a in work.get("authorships") or []
            ]
            formatted.append({
                "Title": work.get("title") or "No title available",
                "Authors": ", ".join(a for a in authors if a) or "No authors available",
                "Year": work.get("publication_year") or "Unknown year",
                "Citations": work.get("cited_by_count") or 0,
                "Venue": (location.get("source") or {}).get("display_name") or "Unknown venue",
                "URL": pdf_url,
                "Abstract": self._abstract(work),
                "arxivId": arxiv_id,
                "IsThesis": work.get("type") == "dissertation",
            })
        return formatted
