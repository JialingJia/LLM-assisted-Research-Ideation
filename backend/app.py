from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import os, re, time, shutil, string
from werkzeug.utils import secure_filename
from functools import lru_cache
from dotenv import load_dotenv
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import CommaSeparatedListOutputParser
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from utils.semantic_scholar import SemanticScholarSearch
from utils.arxiv_search import ArXivSearch
from utils.download_papers import download_papers_with_metadata
from utils.preprocess import process_papers_with_metadata
from utils.rag_basic import load_vector_store, update_vector_store
from utils.logging import log_rag_operation, get_logs, clear_logs
from rag_research_with_ids import ImprovedResearchRAGSystem, SimpleResearchRAG
from datetime import datetime

def get_base_path():
    """Get the base path for data storage - Railway volume if available, otherwise local path."""
    # If running on Railway with a volume
    if 'RAILWAY_VOLUME_MOUNT_PATH' in os.environ:
        base_path = os.environ.get('RAILWAY_VOLUME_MOUNT_PATH')
        print(f"Using Railway volume path: {base_path}")
    else:
        # Local development
        base_path = os.getcwd()
        print(f"Using local development path: {base_path}")
    return base_path

# Load environment variables from .env file
load_dotenv()

# Using relative path to the frontend build directory
REACT_BUILD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'frontend', 'dist'))
app = Flask(__name__, static_folder=REACT_BUILD_DIR)

base_path = get_base_path()
os.makedirs(os.path.join(base_path, 'vector_store'), exist_ok=True)
os.makedirs(os.path.join(base_path, 'new_papers'), exist_ok=True)
os.makedirs(os.path.join(base_path, 'new_chunks'), exist_ok=True)

# Serve React index.html
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_react(path):
    # If path is to a specific file, serve it directly
    if path and os.path.exists(os.path.join(REACT_BUILD_DIR, path)):
        return send_from_directory(REACT_BUILD_DIR, path)
    # Otherwise serve index.html for client-side routing
    return send_from_directory(REACT_BUILD_DIR, 'index.html')

# Configure CORS properly
# CORS(app, origins=["http://localhost:5173", "http://localhost:3000", 
#                     "http://127.0.0.1:5173", "http://127.0.0.1:5000"])
CORS(app, origins=["https://llm-assisted-ri.up.railway.app"])


# HELPER FUNCTIONS
# Find missing pdf url for semantic search from arxiv
def find_arxiv_url_for_paper(paper_title, arxiv_search):
    """
    Find arXiv URL for a paper by searching arXiv with title.
    Returns arXiv PDF URL if found, None otherwise.
    
    Simplified approach without common word filtering.
    """
    try:
        # Handle both string titles and paper objects
        if isinstance(paper_title, dict):
            title = paper_title.get('Title', '')
            
            # Check if paper already has an arXiv ID
            arxiv_id = paper_title.get('arxivId')
            if arxiv_id:
                return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        else:
            title = paper_title
        
        # Clean the title
        clean_title = title.strip()
        if not clean_title:
            return None
            
        # Simply take the first few words of the title for search
        words = clean_title.lower().split()
        search_words = words[:4]  # Just take first 4 words
        
        # Create a focused search query
        focused_query = " ".join(search_words)
        
        # Search arXiv
        results = arxiv_search.search_papers(focused_query, limit=2)
        
        if results and len(results) > 0:
            # Get the PDF URL from the first result
            pdf_url = results[0].get('openAccessPdf', {})
            if isinstance(pdf_url, dict) and pdf_url.get('url'):
                return pdf_url['url']
        
        return None
    except Exception as e:
        print(f"Error in finding arXiv URL: {e}")
        return None

def deduplicate_and_sort_papers(results):
    """
    Deduplicate and sort paper results based on published date.
    When duplicates are found, prefer the arXiv version.
    
    Args:
        results (list): Combined list of papers from different sources
        
    Returns:
        list: Deduplicated and sorted list of papers
    """
    # Create a dictionary to track unique papers by title
    unique_papers = {}
    
    # Process each paper
    for paper in results:
        title = paper.get('Title', '').lower().strip()
        
        # Skip papers without titles
        if not title:
            continue
        
        # If this is the first time we've seen this title, add it
        if title not in unique_papers:
            unique_papers[title] = paper
        else:
            # If we already have this paper, prefer the arXiv version
            existing_paper = unique_papers[title]
            
            if existing_paper.get('source') != 'arxiv' and paper.get('source') == 'arxiv':
                # Replace with arXiv version if available
                unique_papers[title] = paper
            elif existing_paper.get('source') == paper.get('source'):
                # If both from same source, keep the one with more info (e.g., has a URL)
                if not existing_paper.get('URL') and paper.get('URL'):
                    unique_papers[title] = paper
    
    # Convert back to list
    deduplicated_results = list(unique_papers.values())
    
    return deduplicated_results

def auto_search_and_process_papers(query, limit=2, evaluation_criteria=None):
    """
    Automatically search for and process the top N papers related to the query.
    Fully leverages existing duplicate detection in all pipeline stages.
    """
    try:
        print(f"🔍 Auto-searching for top {limit} papers for query: '{query}'")
        log_rag_operation(f"🔍 Auto-searching for top {limit} papers for query: '{query}'")
        
        # Step 0: Check if evaluation criteria is passed, if yes, use query expansion
        search_query = query
        query_expanded = False
        
        if evaluation_criteria and len(evaluation_criteria) > 0:
            # Check if there are actual improvements to work with
            has_improvements = any(
                criterion.get('improvements') and len(criterion.get('improvements', [])) > 0 
                for criterion in evaluation_criteria
            )
            
            if has_improvements:
                print(f"🎯 Using improvement-based query expansion...")
                
                # Initialize RAG system for query expansion
                vector_store_dir = os.path.join(base_path, 'vector_store')

                try:
                    rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
                    
                    # Generate single targeted search query
                    targeted_query = rag_system._generate_targeted_search_query(
                        query=query,
                        evaluation_criteria=evaluation_criteria,
                        model_name="gpt-4.1",
                        temperature=0.7
                    )
                    
                    if targeted_query and targeted_query != query and len(targeted_query) > 10:
                        search_query = targeted_query
                        query_expanded = True
                        print(f"✅ Using targeted search query:", search_query)
                    else:
                        print(f"⚠️ Query expansion didn't improve query, using original")
                        
                except Exception as e:
                    print(f"⚠️ Query expansion error: {e}, using original query")
            else:
                print(f"ℹ️ No improvements found in criteria, using original query")
        
        if not query_expanded:
            print(f"🔍 Auto-searching for top {limit} papers for query: '{search_query}'")
            
        # Step 1: Search for papers from both sources
        papers = []
        
        # Search arXiv
        try:
            arxiv_search = ArXivSearch()
            arxiv_papers = arxiv_search.search_papers(search_query, limit=limit*2)  
            arxiv_formatted = arxiv_search.format_results(arxiv_papers)
            for paper in arxiv_formatted:
                paper['source'] = 'arxiv'
                papers.append(paper)
        except Exception as e:
            print(f"❌ ArXiv search failed: {e}")
        
        # Search Semantic Scholar
        try:
            S2_api_key = os.environ.get("S2_API_KEY")
            if S2_api_key:
                sem_search = SemanticScholarSearch(api_key=S2_api_key)
                sem_papers = sem_search.search_papers(search_query, limit=limit*2)
                sem_formatted = sem_search.format_results(sem_papers)
                for paper in sem_formatted:
                    paper['source'] = 'semantic_scholar'
                    papers.append(paper)
        except Exception as e:
            print(f"❌ Semantic Scholar search failed: {e}")
        
        if not papers:
            return {
                'message': 'No recent papers found for this topic',
                'found_papers': 0,
                'new_papers': 0,
                'new_chunks': 0
            }
        
        # Step 2: Deduplicate and select top papers
        deduplicated_papers = deduplicate_and_sort_papers(papers)
        selected_papers = deduplicated_papers[:limit]
        
        print(f"📄 Auto-selected {len(selected_papers)} papers")
        log_rag_operation(f"📄 Auto-selected {len(selected_papers)} papers")
        for i, paper in enumerate(selected_papers, 1):
            title = paper.get('Title', 'Unknown')[:60]
            year = paper.get('Year', 'N/A')
            print(f"  {i}. {title}... ({year})")
        
        # Step 3: Set up directories
        download_dir = os.path.join(base_path, 'new_papers')
        processed_dir = os.path.join(base_path, 'new_chunks')
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        
        os.makedirs(download_dir, exist_ok=True)
        os.makedirs(processed_dir, exist_ok=True)
        os.makedirs(vector_store_dir, exist_ok=True)
        
        # Step 4: Download papers - KEEP TRACK OF NEW VS EXISTING
        print(f"📥 Downloading papers (with duplicate detection)...")
        all_papers, new_papers_count = download_papers_with_metadata(selected_papers, save_dir=download_dir)
        
        # Step 5: Process papers
        print(f"🔄 Processing papers (with duplicate detection)...")
        new_documents = process_papers_with_metadata(
            pdf_dir=download_dir,
            output_dir=processed_dir,
            chunk_size=400,
            chunk_overlap=50,
            structure_aware=True
        )
        
        new_chunks_count = len(new_documents)
        print(f"📝 Processing results: {new_chunks_count} new chunks created")
        
        # Step 6: Update vector store if needed
        if new_chunks_count > 0:
            print(f"🗃️ Updating vector store (with duplicate detection)...")
            existing_store = load_vector_store(vector_store_dir, embedding_model="text-embedding-3-large")
            
            updated_store = update_vector_store(
                vector_store=existing_store,
                new_chunks_dir=processed_dir,
                embedding_model="text-embedding-3-large"
            )
            print(f"✅ Vector store updated with new chunks")
        else:
            print(f"ℹ️ No new chunks to add to vector store")
        
        # Prepare response
        if new_papers_count > 0:
            message = f"Added {new_papers_count} new papers"
        else:
            message = "The most recent relevant papers have been incorporated in the database"
            
        processed_papers_info = []
        for i, paper in enumerate(selected_papers):
            if not paper.get('URL'):
                print(f"Skipping paper {i+1}/{len(selected_papers)}: No URL provided")
                continue
            
            processed_papers_info.append({
                'title': paper.get('Title', f'Unknown_Paper_{i}'),
                'authors': paper.get('Authors', ''),
                'years': paper.get('Year', '')
            })
            
        return {
            'message': message,
            'found_papers': new_papers_count,
            'new_papers': processed_papers_info,
            'new_chunks': new_chunks_count
        }
        
    except Exception as e:
        print(f"❌ Error in auto-search: {e}")
        import traceback
        traceback.print_exc()
        return {
            'message': f'Auto-search encountered an issue: {str(e)}',
            'found_papers': 0, 
            'new_papers': 0,
            'new_chunks': 0
        }

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy"})

@app.route('/api/generate', methods=['POST', 'OPTIONS'])
def generate_research():
    # Handle preflight OPTIONS request explicitly
    if request.method == 'OPTIONS':
        return '', 200
        
    data = request.json
    query = data.get('query', '')
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No research scope provided'
        }), 400
    
    try:
        # Process the query to extract topics
        topics = [topic.strip() for topic in query.split(',')] if ',' in query else query
        
        print(f"Generating ideas for topics: {topics}")
        
        # Initialize SimpleResearchRAG
        vector_store_dir = os.path.join(base_path, 'vector_store')
        rag_system = SimpleResearchRAG(
            vector_store_dir=vector_store_dir,
            embedding_model="text-embedding-3-large"
        )
        
        # Generate ideas using RAG-enhanced method
        ideas, combined_topic = rag_system.generate_research_ideas(
            topics=topics,
            num_ideas=3,
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            temperature=0.7,
            top_k=5,
            use_web_search=False
        )
        
        return jsonify({
            'status': 'success',
            'combined_topic': combined_topic,
            'ideas': ideas
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating research ideas: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating research ideas: {str(e)}'
        }), 500
        
@app.route('/api/search', methods=['POST'])
def search_papers():
    data = request.json
    query = data.get('query', '')
    source = data.get('source', 'both')  # 'semantic', 'arxiv', or 'both'
    limit = data.get('limit', 10)
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No search query provided'
        }), 400
    
    results = []
    
    log_rag_operation(f"🔍 Searching relevant papers...")
    try:
        # Search Semantic Scholar if requested
        if source in ['semantic', 'both']:
            S2_api_key = os.environ.get("S2_API_KEY")
            sem_search = SemanticScholarSearch(api_key=S2_api_key)
            sem_papers = sem_search.search_papers(query, limit=limit)
            sem_formatted = sem_search.format_results(sem_papers)
            
            for paper in sem_formatted:
                paper['source'] = 'semantic_scholar'
                if 'Abstract' not in paper or not paper['Abstract']:
                    paper['Abstract'] = "Abstract not available"
                results.append(paper)
                
        # Search arXiv if requested
        if source in ['arxiv', 'both']:
            arxiv_search = ArXivSearch()
            arxiv_papers = arxiv_search.search_papers(query, limit=limit)
            arxiv_formatted = arxiv_search.format_results(arxiv_papers)
            
            for paper in arxiv_formatted:
                paper['source'] = 'arxiv'
                if 'Abstract' not in paper or not paper['Abstract']:
                    paper['Abstract'] = "Abstract not available"
                results.append(paper)
        
        # if source in ['semantic', 'both'] and arxiv_search is not None:
        #     for paper in results:
        #         if paper.get('source') == 'semantic_scholar' and not paper.get('URL'):
        #             print(f"Searching arXiv for URL replacement: {paper.get('Title', '')[:50]}...")
        #             arxiv_url = find_arxiv_url_for_paper(
        #                 paper.get('Title', ''),
        #                 arxiv_search
        #             )
        #             if arxiv_url:
        #                 paper['URL'] = arxiv_url
        #                 paper['url_source'] = 'arxiv_enhanced'
        #                 print(f"✅ Found arXiv URL replacement")
        #             else:
        #                 print(f"❌ No arXiv URL found")
        
        # Deduplicate and sort results by publication date
        deduplicated_sorted_results = deduplicate_and_sort_papers(results)
        
        return jsonify({
            'status': 'success',
            'results': deduplicated_sorted_results
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error searching papers: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error searching papers: {str(e)}'
        }), 500
        
@app.route('/api/download', methods=['POST'])
def download_papers():
    data = request.json
    papers = data.get('papers', [])
    
    if not papers:
        return jsonify({
            'status': 'error',
            'message': 'No papers provided for download'
        }), 400
        
    try:
        download_dir = os.path.join(base_path, 'new_papers')        
        processed_dir = os.path.join(base_path, 'new_chunks')
        vector_store_dir = os.path.join(base_path, 'vector_store')
        
        # Ensure directories exist
        os.makedirs(download_dir, exist_ok=True)
        os.makedirs(processed_dir, exist_ok=True)
        os.makedirs(vector_store_dir, exist_ok=True)
        
        # Download papers (with abstract fallback)
        print(f"Downloading {len(papers)} papers...")
        downloaded_items, new_items_count = download_papers_with_metadata(papers, save_dir=download_dir)
        
        # Count how many were PDFs vs abstract-only
        pdf_count = sum(1 for item in downloaded_items if item.get('file_path', '').endswith('.pdf'))
        abstract_only_count = sum(1 for item in downloaded_items 
                               if item.get('file_path', '').endswith('_abstract_only.json'))
        
        print(f"Downloaded {pdf_count} PDFs and created {abstract_only_count} abstract-only records")

        # Process papers
        chunk_size = 400  # Tokens per chunk
        chunk_overlap = 50  # Tokens overlap between chunks
        
        print(f"Processing downloaded papers...")
        documents = process_papers_with_metadata(
            pdf_dir=download_dir,
            output_dir=processed_dir,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            structure_aware=True
        )
        print(f"Created {len(documents)} chunks")
        
        # Load existing vector store
        print(f"Loading vector store...")
        existing_store = load_vector_store(
            vector_store_dir, 
            embedding_model="text-embedding-3-large"
        )

        # Update it with new chunks
        print(f"Updating vector store with new chunks...")
        updated_store = update_vector_store(
            vector_store=existing_store,
            new_chunks_dir=processed_dir,
            embedding_model="text-embedding-3-large"
        )
        
        # Calculate success rates for better reporting
        total_attempted = len(papers)
        total_processed = pdf_count + abstract_only_count
        pdf_success_rate = f"{pdf_count}/{total_attempted}"
        abstract_fallback_rate = f"{abstract_only_count}/{total_attempted - pdf_count}"
        
        return jsonify({
            'status': 'success',
            'download_message': f'Processed {total_processed} papers ({pdf_count} PDFs, {abstract_only_count} abstracts)',
            'process_message': f'Successfully processed {len(documents)} chunks and updated vector store',
            'downloaded_count': total_processed,
            'pdf_count': pdf_count,
            'abstract_count': abstract_only_count,
            'pdf_success_rate': pdf_success_rate,
            'abstract_fallback_rate': abstract_fallback_rate,
            'chunks_count': len(documents)
        })
            
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error processing papers: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error processing papers: {str(e)}'
        }), 500


@app.route('/api/synthesize', methods=['POST'])
def generate_synthesis():
    data = request.json
    query = data.get('query', '')
    instruction = data.get('instruction', '')
    specific_file_ids = data.get('specific_file_ids', [])
    literature = data.get('literature', '') 
    researchgoals = data.get('research_goals', '')
    studyplan = data.get('study_plan', '')
    
    print("specific ids:", specific_file_ids)
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No research query provided'
        }), 400
    
    try:
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        # Generate literature synthesis only
        literature_synthesis, url_mapping = rag_system.generate_single_research_output(
            query=query,
            prompt_type="literature_exploration",
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            literature=literature,
            research_questions=researchgoals,
            study_plan=studyplan,
            user_instruction=instruction,
            temperature=0.6,
            top_k=5,
            word_limit=250,
            use_web_search=True,
            specific_file_ids=specific_file_ids
        )
        
        return jsonify({
            'status': 'success',
            'synthesis': literature_synthesis,
            'url_mapping': url_mapping
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating synthesis: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating synthesis: {str(e)}'
        }), 500
        
@app.route('/api/questions', methods=['POST'])
def generate_questions():
    data = request.json
    query = data.get('query', '')
    instruction = data.get('instruction', '')
    specific_file_ids = data.get('specific_file_ids', [])
    literature = data.get('literature', '') 
    researchgoals = data.get('research_goals', '')
    studyplan = data.get('study_plan', '')
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No research query provided'
        }), 400
    
    try:
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        # Generate research questions
        research_questions, url_mapping = rag_system.generate_single_research_output(
            query=query,
            prompt_type="research_goals",
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            user_instruction=instruction,
            literature=literature,
            research_questions=researchgoals,
            study_plan=studyplan,
            temperature=0.6,
            top_k=2,
            word_limit=150,
            use_web_search=True,
            specific_file_ids=specific_file_ids
        )
        
        return jsonify({
            'status': 'success',
            'research questions': research_questions,
            'url_mapping': url_mapping
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating research questions: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating research questions: {str(e)}'
        }), 500

@app.route('/api/plan', methods=['POST'])
def generate_plan():
    data = request.json
    query = data.get('query', '')
    instruction = data.get('instruction', '')
    specific_file_ids = data.get('specific_file_ids', [])  # Change from specific_file_id
    literature = data.get('literature', '') 
    researchgoals = data.get('research_goals', '')
    studyplan = data.get('study_plan', '')
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No research query provided'
        }), 400
    
    try:
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        # Generate literature synthesis only
        study_plan, url_mapping = rag_system.generate_single_research_output(
            query=query,
            prompt_type="study_plan",
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            user_instruction=instruction,
            literature=literature,
            research_questions=researchgoals,
            study_plan=studyplan,
            temperature=0.6,
            top_k=2,
            word_limit=300,
            use_web_search=True,
            specific_file_ids=specific_file_ids,
        )
        
        return jsonify({
            'status': 'success',
            'study plan': study_plan,
            'url_mapping': url_mapping
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating study plan: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating study plan: {str(e)}'
        }), 500
        
@app.route('/api/evaluate', methods=['POST'])
def evaluate_research():
    data = request.json
    research_data = data.get('researchData', {})
    criteria = data.get('criteria', [])
    
    if not criteria or not research_data.get('researchIdea', ''):
        return jsonify({
            'status': 'error',
            'message': 'Missing required data: criteria and research idea are required'
        }), 400
    
    try:        
        # Initialize SimpleResearchRAG
        vector_store_dir = os.path.join(base_path, 'vector_store')
        rag_system = SimpleResearchRAG(
            vector_store_dir=vector_store_dir,
            embedding_model="text-embedding-3-large"
        )
        
        # Perform RAG-enhanced evaluation
        evaluation_results = rag_system.evaluate_research(
            research_data=research_data,
            criteria=criteria,
            model_name="claude-3-7-sonnet-latest",
            temperature=0.7,
            top_k=4,
            use_web_search=False
        )
        
        return jsonify({
            'status': 'success',
            'evaluation': evaluation_results
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error performing evaluation: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error performing evaluation: {str(e)}'
        }), 500

@app.route('/api/research_pipeline', methods=['POST'])
def run_pipeline():
    data = request.json
    query = data.get('query', '')
    evaluation_criteria = data.get('evaluation_criteria', None)
    current_research = data.get('current_research', None)
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No research query provided'
        }), 400
    
    try:
        
        # Add Auto-search for latest papers before synthesis
        print(f"🔍 Step 0: Auto-searching for latest papers related to: '{query}'")
        auto_search_results = auto_search_and_process_papers(query, limit=5)
        
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        word_limits = {
            "literature_exploration": 250,
            "research_goals": 100,
            "study_plan": 300
        }
        
        results = rag_system.run_research_pipeline(
            query=query,
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            temperature=0.5,
            top_k=10,
            word_limit=word_limits,
            use_web_search=True,
            evaluation_criteria=evaluation_criteria,
            current_research=current_research,
            generate_new_idea=False 
        )
        
        return jsonify({
            'status': 'success',
            'literature': results["literature_exploration"],
            'research_goals': results["research_goals"],
            'study_plan': results["study_plan"],
            'url_mapping': results.get("url_mapping", {}), 
            "auto_search_info": auto_search_results
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating synthesis: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating synthesis: {str(e)}'
        }), 500
        
@app.route('/api/research_pipeline_with_selected_search', methods=['POST'])
def run_pipeline_with_selected_search():
    data = request.json
    query = data.get('query', '')
    specific_file_ids = data.get('specific_file_ids', [])
    evaluation_criteria = data.get('evaluation_criteria', None)
    current_research = data.get('current_research', None)
    
    if not query:
        return jsonify({
            'status': 'error',
            'message': 'No research query provided'
        }), 400
    
    try:
        
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        word_limits = {
            "literature_exploration": 250,
            "research_goals": 100,
            "study_plan": 300
        }
        
        results = rag_system.run_research_pipeline(
            query=query,
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            temperature=0.5,
            top_k=5,
            word_limit=word_limits,
            use_web_search=True,
            specific_file_ids=specific_file_ids,
            evaluation_criteria=evaluation_criteria,
            current_research=current_research,
            generate_new_idea=False 
        )
        
        return jsonify({
            'status': 'success',
            'literature': results["literature_exploration"],
            'research_goals': results["research_goals"],
            'study_plan': results["study_plan"],
            'url_mapping': results.get("url_mapping", {})
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating synthesis: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating synthesis: {str(e)}'
        }), 500

@app.route('/api/research_refine', methods=['POST'])
def refine_research():
    data = request.json
    original_query = data.get('query', '')
    current_research = data.get('current_research', {})
    evaluation_criteria = data.get('evaluation_criteria', [])
    specific_file_ids = data.get('specific_file_ids', [])
    generate_new_idea = data.get('generate_new_idea', True)
    
    if not original_query:
        return jsonify({
            'status': 'error',
            'message': 'No research query provided'
        }), 400
    
    try:
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        improved_idea = original_query  # Default to using original query
        
        # Only generate a new idea if requested
        if generate_new_idea:
            print(f"🔄 Generating improved research idea based on evaluation...")
            current_idea = current_research.get('research_idea', '')
            
            improved_idea = rag_system.generate_improved_research_idea(
                query=original_query,
                evaluation_criteria=evaluation_criteria,
                current_research_idea=current_idea,
                # model_name="gpt-4.1-nano",
                model_name="gpt-4.1",
                temperature=0.7
            )
            
            print(f"✅ Generated improved research idea: '{improved_idea}'")
        else:
            print(f"🔄 Using original research idea as requested")
            
        # Add Auto-search for latest papers before synthesis
        print(f"🔍 Step 0: Auto-searching for latest papers related to: '{improved_idea}'")
        auto_search_results = auto_search_and_process_papers(improved_idea, limit=5, evaluation_criteria=evaluation_criteria)
        
        # Now use the improved idea as the query for the research pipeline
        word_limits = {
            "literature_exploration": 250,
            "research_goals": 150,
            "study_plan": 300
        }
        
        # Generate refined research using the new idea as the query
        results = rag_system.run_research_pipeline(
            query=improved_idea,
            # model_name="gpt-4.1-mini",
            model_name="gpt-4.1",
            temperature=0.5,
            top_k=8,
            word_limit=word_limits,
            use_web_search=True,
            specific_file_ids=specific_file_ids,
            evaluation_criteria=evaluation_criteria,
            current_research=current_research,
            generate_new_idea=False 
        )
        
        response_data = {
            'status': 'success',
            'new_research_idea': improved_idea,
            'literature': results.get("literature_exploration", ""),
            'research_goals': results.get("research_goals", ""),
            'study_plan': results.get("study_plan", ""),
            "auto_search_info": auto_search_results,
            'url_mapping': results.get("url_mapping", {})
        }
        
        return jsonify(response_data)
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error refining research: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error refining research: {str(e)}'
        }), 500
        
@app.route('/api/generate_criteria', methods=['POST'])
def generate_criteria():
    data = request.json
    existing_criteria = data.get('existing_criteria', [])
    research_idea = data.get('research_idea', '')
    
    if not existing_criteria:
        return jsonify({
            'status': 'error',
            'message': 'No existing criteria provided'
        }), 400
    
    try:
        # Initialize LLM
        # llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0.7)
        llm = ChatOpenAI(model="gpt-4.1", temperature=0.7)
        
        # Format existing criteria for the prompt
        criteria_text = ""
        for criterion in existing_criteria:
            criteria_text += f"- {criterion['name']}: {criterion['description']}\n"
        
        # Create a prompt template
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are an expert in research evaluation criteria design."),
            ("user", """
            Generate a new evaluation criteria for assessing research proposals that is different from the existing criteria.
            
            Research idea: {research_idea}
            
            Existing criteria:
            {criteria_text}
            
            Create ONE new criteria with:
            1. A short name (1-3 words)
            2. A clear description (1-2 sentences)
            
            The new criteria should:
            - Not duplicate concepts in existing criteria
            - Be relevant to evaluating academic research
            - Focus on an important aspect not covered by existing criteria
            
            Return your response as a JSON object with the following structure:
            {{
                "name": "Criteria Name",
                "description": "Description of the criteria"
            }}
            
            Only return valid JSON. Do not include any other text in your response.
            """)
        ])
        
        # Set up a JSON output parser
        parser = JsonOutputParser()
        
        # Create the LangChain pipeline
        chain = prompt | llm | parser
        
        # Run the chain
        new_criteria = chain.invoke({
            "research_idea": research_idea,
            "criteria_text": criteria_text
        })
        
        return jsonify({
            'status': 'success',
            'criteria': new_criteria
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating criteria: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating criteria: {str(e)}'
        }), 500
      
@app.route('/api/generate_more_reflections', methods=['POST'])
def generate_more_reflections():
    data = request.json
    research_data = data.get('researchData', {})
    criterion = data.get('criterion', {})
    existing_reflections = data.get('existingReflections', [])
    
    if not criterion or not research_data.get('researchIdea', ''):
        return jsonify({
            'status': 'error',
            'message': 'Missing required data: criterion and research idea are required'
        }), 400
    
    try:        
        # Initialize SimpleResearchRAG
        vector_store_dir = os.path.join(base_path, 'vector_store')
        rag_system = SimpleResearchRAG(
            vector_store_dir=vector_store_dir,
            embedding_model="text-embedding-3-large"
        )
        
        # Generate additional reflections using RAG
        additional_reflections = rag_system.generate_more_reflections(
            research_data=research_data,
            criterion=criterion,
            existing_reflections=existing_reflections,
            model_name="claude-3-7-sonnet-latest",
            temperature=0.5,
            top_k=6,
            use_web_search=False
        )
        
        return jsonify({
            'status': 'success',
            'reflections': additional_reflections
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating additional reflections: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating additional reflections: {str(e)}'
        }), 500

@app.route('/api/generate_improvements', methods=['POST'])
def generate_improvements():
    data = request.json
    research_data = data.get('researchData', {})
    criteria = data.get('criteria', [])
    feedbackData = data.get('feedbackData', {})
    
    # Extract research components
    research_idea = research_data.get('researchIdea', '')
    literature_synthesis = research_data.get('literatureSynthesis', '')
    research_goals = research_data.get('researchGoals', '')
    study_plan = research_data.get('studyPlan', '')
    
    if not criteria or not research_idea:
        return jsonify({
            'status': 'error',
            'message': 'Missing required data: criteria and research idea are required'
        }), 400
    
    try:        
        # Get API key from environment variable
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return jsonify({
                'status': 'error',
                'message': 'ANTHROPIC_API_KEY environment variable not set'
            }), 500
        
        # Initialize the Claude model through LangChain
        model = ChatAnthropic(
            model="claude-3-7-sonnet-latest",
            anthropic_api_key=api_key,
            temperature=0.4,
            max_tokens=6000
        )
        
        # Set up a JSON output parser
        parser = JsonOutputParser()
        
        # Format criteria list and feedback for the prompt
        criteria_and_feedback = ""
        
        for criterion in criteria:
            criterion_id = criterion.get('id')
            criterion_name = criterion.get('name', '')
            criterion_description = criterion.get('description', '')
            
            # Get feedback for this criterion
            criterion_feedback = feedbackData.get(str(criterion_id), {})
            positive_reflections = []
            negative_reflections = []
            neutral_reflections = []
            
            # Sort reflections based on feedback
            for reflection_id, feedback in criterion_feedback.items():
                reflection_text = feedback.get('text', '')
                feedback_type = feedback.get('feedback', 'neutral')
                
                if feedback_type == 'positive':
                    positive_reflections.append(reflection_text)
                elif feedback_type == 'negative':
                    negative_reflections.append(reflection_text)
                else:
                    neutral_reflections.append(reflection_text)
            
            # Add to the prompt
            criteria_and_feedback += f"## {criterion_name}: {criterion_description}\n\n"
            
            if positive_reflections:
                criteria_and_feedback += "Reflections with positive feedback (important to address):\n"
                for reflection in positive_reflections:
                    criteria_and_feedback += f"- 👍 {reflection}\n"
                criteria_and_feedback += "\n"
            
            if negative_reflections:
                criteria_and_feedback += "Reflections with negative feedback (less important):\n"
                for reflection in negative_reflections:
                    criteria_and_feedback += f"- 👎 {reflection}\n"
                criteria_and_feedback += "\n"
            
            if neutral_reflections:
                criteria_and_feedback += "Reflections without specific feedback:\n"
                for reflection in neutral_reflections:
                    criteria_and_feedback += f"- {reflection}\n"
                criteria_and_feedback += "\n"
            
            criteria_and_feedback += "---\n\n"
        
        # Create a prompt template for improvement suggestions
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", "You are an expert research advisor with extensive experience in providing practical, actionable advice to improve research proposals. Your suggestions are specific, detailed, and directly address evaluation feedback. Your responses must be in valid JSON format."),
            ("user", """
            Generate improvement suggestions for a research proposal based on provided feedback.
            
            # Research Summary
            
            ## Research Idea
            {research_idea}
            
            ## Literature Synthesis
            {literature_synthesis}
            
            ## Research Goals
            {research_goals}
            
            ## Study Plan
            {study_plan}
            
            # Evaluation Criteria and Feedback
            {criteria_and_feedback}
            
            Please generate specific improvement suggestions for this research proposal only if you find the criteria are not met:
            1. Prioritize addressing reflections with positive feedback (👍) first
            2. Provide concrete, actionable suggestions that directly address the reflections
            3. Include one suggestion per criterion
            4. Are specific enough to implement but not overly prescriptive
            
            Return your suggestions as a JSON object with this structure:
            {{
                "improvements": [
                    {{
                        "criteriaId": 1, 
                        "criteriaName": "Criterion Name",
                        "suggestions": [
                            "Detailed actionable suggestion",
                        ]
                    }},
                    {{
                        "criteriaId": 2,
                        "criteriaName": "Another Criterion",
                        "suggestions": [
                            "Detailed actionable suggestion"
                        ]
                    }},
                    ...
                ]
            }}
            
            Only return valid JSON. Do not include any other text in your response.
            """)
        ])
        
        # Create the LangChain pipeline
        chain = prompt_template | model | parser
        
        # Run the chain
        improvement_results = chain.invoke({
            "research_idea": research_idea,
            "literature_synthesis": literature_synthesis,
            "research_goals": research_goals,
            "study_plan": study_plan,
            "criteria_and_feedback": criteria_and_feedback
        })
        
        return jsonify({
            'status': 'success',
            'improvements': improvement_results.get('improvements', [])
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error generating improvements: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error generating improvements: {str(e)}'
        }), 500
        
@app.route('/api/revise_text', methods=['POST'])
def revise_text():
    data = request.json
    selected_text = data.get('selected_text', '')
    instruction = data.get('instruction', '')
    is_cursor_only = data.get('is_cursor_only', False)
    section_type = data.get('section_type', 'literature')
    research_idea = data.get('research_idea', '')
    section_content = data.get('section_content', '')
    
    if not instruction:
        return jsonify({
            'status': 'error',
            'message': 'No instruction provided'
        }), 400
    
    try:
        # Determine if this is a replacement or insertion
        if is_cursor_only:
            # Get cursor position
            cursor_position = data.get('cursor_position', 0)
            # Split content at cursor position
            content_before_cursor = section_content[:cursor_position]
            content_after_cursor = section_content[cursor_position:]
            
            # Construct prompt for insertion
            prompt = f"""
            You are helping a researcher revise their research document.
            
            Section Type: {section_type}
            Research Topic: {research_idea}
            
            Current content of this section:
            {section_content}
            
            The researcher wants to INSERT new text at a specific position marked by [CURSOR].
            Here's the content with the cursor position marked:
            {content_before_cursor}[CURSOR]{content_after_cursor}
            
            The instruction for what to insert is: "{instruction}"
            
            Please output answer to put into the CURSOR point, please make sure the consider the context before and after.
            """
        else:
            # Construct prompt for replacement
            prompt = f"""
            You are helping a researcher revise their research document.
            
            Section Type: {section_type}
            Research Topic: {research_idea}
            
            Current content of this section:
            {section_content}
            
            The researcher has selected the following text to REPLACE:
            {selected_text}
            
            The instruction for this revision is: "{instruction}"
            
            Please output answer to replace the selected text based on user instruction.
            """
        
        llm = ChatOpenAI(
            model="gpt-4.1",
            temperature=0.5,
            max_tokens=200
        )
        
        # Create a chat prompt template
        chat_prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful research assistant that helps researchers revise their documents."),
            ("user", prompt)
        ])
        
        print(prompt)
        
        # Create chain and invoke
        chain = chat_prompt | llm
        response = chain.invoke({})
        
        if hasattr(response, 'content'):
            revised_text = response.content
        elif isinstance(response, dict) and 'content' in response:
            revised_text = response['content']
        else:
            response_str = str(response)
            content_match = re.search(r"content='([^']+)'", response_str)
            if content_match:
                revised_text = content_match.group(1)
            else:
                revised_text = response_str
        
        return jsonify({
            'status': 'success',
            'revised_text': revised_text,
            'success': True
        })
    
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"Error revising text: {e}")
        print(f"Traceback: {error_traceback}")
        return jsonify({
            'status': 'error',
            'message': f'Error revising text: {str(e)}',
            'success': False
        }), 500
        
@app.route('/api/logs', methods=['GET', 'OPTIONS'])
def get_rag_logs():
    """Return recent RAG operation logs."""
    # Handle preflight OPTIONS request explicitly
    if request.method == 'OPTIONS':
        response = app.make_default_options_response()
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
        response.headers.add('Access-Control-Allow-Methods', 'GET')
        return response
        
    # Get the limit parameter if provided
    limit = request.args.get('limit', type=int)
    
    try:
        # Get logs using the utility function
        logs_list = get_logs(limit)
        
        # Additional safety - sanitize each log entry
        sanitized_logs = []
        for log in logs_list:
            try:
                # Create a sanitized copy with only string values
                sanitized_log = {
                    "timestamp": str(log.get("timestamp", "")),
                    "level": str(log.get("level", "INFO")),
                    "message": str(log.get("message", ""))
                }
                sanitized_logs.append(sanitized_log)
            except Exception as e:
                # If an entry can't be sanitized, add an error entry instead
                sanitized_logs.append({
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "level": "ERROR",
                    "message": f"Error processing log entry: {str(e)}"
                })
        
        response = jsonify({
            'status': 'success',
            'logs': sanitized_logs
        })
        
        # Add CORS headers to the response
        response.headers.add('Access-Control-Allow-Origin', '*')
        
        return response
    except Exception as e:
        # Handle any exceptions in the endpoint
        app.logger.error(f"Error in logs endpoint: {str(e)}")
        
        # Return a safe error response
        response = jsonify({
            'status': 'error',
            'message': f"Error retrieving logs: {str(e)}",
            'logs': []
        })
        
        # Add CORS headers to the response
        response.headers.add('Access-Control-Allow-Origin', '*')
        
        return response
    
@app.route('/api/logs/clear', methods=['DELETE', 'OPTIONS'])
def clear_rag_logs():
    """Clear all RAG operation logs."""
    # Handle preflight OPTIONS request explicitly
    if request.method == 'OPTIONS':
        response = app.make_default_options_response()
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
        response.headers.add('Access-Control-Allow-Methods', 'DELETE')
        return response
        
    try:        
        # Clear all logs
        clear_logs()
        
        response = jsonify({
            'status': 'success',
            'message': 'Logs cleared successfully'
        })
        
        # Add CORS headers to the response
        response.headers.add('Access-Control-Allow-Origin', '*')
        
        return response
        
    except Exception as e:
        # Handle any exceptions in the endpoint
        app.logger.error(f"Error clearing logs: {str(e)}")
        
        # Return a safe error response
        response = jsonify({
            'status': 'error',
            'message': f"Error clearing logs: {str(e)}"
        })
        
        # Add CORS headers to the response
        response.headers.add('Access-Control-Allow-Origin', '*')
        
        return response, 500

if __name__ == '__main__':
    # Check if OPENAI_API_KEY environment variable is set
    if 'OPENAI_API_KEY' not in os.environ:
        print("Warning: OPENAI_API_KEY environment variable is not found in environment or .env file.")
        print("Please make sure you have a .env file with your OPENAI_API_KEY.")
    else:
        print("OPENAI_API_KEY found. Ready to generate research ideas!")
    
    app.run(debug=True, port=5000)