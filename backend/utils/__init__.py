from .updatedPrompts import get_research_prompt
from .semantic_scholar import SemanticScholarSearch
from .arxiv_search import ArXivSearch
from .download_papers import download_papers_with_metadata
from .preprocess import process_papers_with_metadata
from .logging import log_rag_operation, get_logs, clear_logs
# from .build_vector_store import build_vector_store
from .rag_basic import (
    load_vector_store,
    retrieve_and_prepare_citations,
    retrieve_and_prepare_citations_with_ids,
    process_citation_with_ids,
    process_citations,
    perform_web_search,
    update_vector_store,
    add_citation_ids_to_existing_store,
    create_vector_store,
    build_vector_store,
    load_processed_chunks
)
from .vector_store_cleanup import (
    cleanup_vector_store,
    get_vector_store_stats,
    identify_unique_papers
)