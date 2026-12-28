"""Where arXiv papers were published: journal or conference and DOI, from Semantic Scholar."""
import html
import json
import os
import re
import threading
import time
from typing import Dict, List, Optional

import requests

from .openalex import ARXIV_RE

BATCH_URL = "https://api.semanticscholar.org/graph/v1/paper/batch"
MAX_BATCH = 500
MAX_ATTEMPTS = 4
# A preprint may be published later, so ask again after a while
RECHECK_SECONDS = 30 * 24 * 3600
# Repositories that Semantic Scholar and OpenAlex list as venues
PREPRINT_RE = re.compile(
    r"arxiv|biorxiv|medrxiv|\bssrn\b|social science research network|research papers in economics|^unknown venue$",
    re.IGNORECASE
)

cache_lock = threading.Lock()

def is_published_venue(venue: Optional[str]) -> bool:
    """Whether this names a journal or conference, not a preprint server or nothing."""
    return bool(venue and venue.strip()) and not PREPRINT_RE.search(venue)

def arxiv_id(url: Optional[str]) -> Optional[str]:
    match = ARXIV_RE.search(url or "")
    return match.group(1) if match else None

def _fetch(ids: List[str]) -> Optional[List[Optional[dict]]]:
    """Semantic Scholar's records for arXiv IDs, in the same order, or None if it can't be reached."""
    api_key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    for attempt in range(MAX_ATTEMPTS):
        try:
            response = requests.post(
                BATCH_URL,
                params={"fields": "venue,journal,externalIds"},
                json={"ids": [f"ARXIV:{i}" for i in ids]},
                headers={"x-api-key": api_key} if api_key else {},
                timeout=10
            )
            # Without a key the rate limit is shared by everyone, so this is common
            if response.status_code == 429 and attempt < MAX_ATTEMPTS - 1:
                time.sleep(attempt + 1)
                continue
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            print(f"⚠️ Publication lookup failed: {e}")
            return None

def _publication(record: Optional[dict]) -> Dict[str, str]:
    record = record or {}
    names = [(record.get("journal") or {}).get("name"), record.get("venue")]
    venue = next((html.unescape(name).strip() for name in names if is_published_venue(name)), "")
    doi = (record.get("externalIds") or {}).get("DOI") or ""
    if doi.lower().startswith("10.48550/"):  # arXiv's own DOIs
        doi = ""
    return {"venue": venue, "doi": doi}

def find_publications(ids: List[str], cache_path: str) -> Dict[str, Dict[str, str]]:
    """
    Look up where arXiv papers were published, remembering the answers in cache_path.
    
    Returns:
        arXiv ID -> {"venue", "doi"}, each empty if unknown. IDs that could not be looked up are left out.
    """
    with cache_lock:
        try:
            with open(cache_path, encoding="utf-8") as f:
                cache = json.load(f)
        except (OSError, ValueError):
            cache = {}
        
        def is_known(i):
            entry = cache.get(i)
            return entry and (entry["venue"] or time.time() - entry["checked"] < RECHECK_SECONDS)
        
        missing = [i for i in dict.fromkeys(ids) if not is_known(i)]
        found = False
        for start in range(0, len(missing), MAX_BATCH):
            batch = missing[start:start + MAX_BATCH]
            records = _fetch(batch)
            if records is None:
                break
            for i, record in zip(batch, records):
                cache[i] = {**_publication(record), "checked": time.time()}
            found = True
        
        if found:
            try:
                with open(cache_path + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(cache, f, indent=1)
                os.replace(cache_path + ".tmp", cache_path)
            except OSError as e:
                print(f"⚠️ Could not save publication lookups: {e}")
    return {i: cache[i] for i in ids if i in cache}
