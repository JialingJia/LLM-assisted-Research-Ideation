from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import os
import re
import time
import shutil
from werkzeug.utils import secure_filename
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
# from utils.build_vector_store import build_vector_store
from rag_research_with_ids import ImprovedResearchRAGSystem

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

# Add a debug route to check if server is running
# @app.route('/', methods=['GET'])
# def root():
#     return jsonify({
#         "message": "Research Idea Generator API is running",
#         "endpoints": {
#             "health_check": "/api/health [GET]",
#             "generate_ideas": "/api/generate [POST]",
#             "search_papers": "/api/search [POST]",
#         }
#     })

# Add this function to your app.py for debugging

@app.route('/api/debug_vector_store', methods=['GET'])
def debug_vector_store():
    """Debug endpoint to check vector store status"""
    try:
        vector_store_dir = os.path.join(base_path, 'vector_store')
        
        debug_info = {
            'base_path': base_path,
            'vector_store_dir': vector_store_dir,
            'directory_exists': os.path.exists(vector_store_dir),
            'directory_contents': [],
            'is_directory': os.path.isdir(vector_store_dir) if os.path.exists(vector_store_dir) else False,
            'permissions': None
        }
        
        # Check directory contents
        if os.path.exists(vector_store_dir):
            try:
                contents = os.listdir(vector_store_dir)
                debug_info['directory_contents'] = contents
                debug_info['file_count'] = len(contents)
                
                # Check for ChromaDB specific files
                chroma_files = [f for f in contents if 'chroma' in f.lower() or f.endswith('.sqlite3')]
                debug_info['chroma_files'] = chroma_files
                
                # Check permissions
                debug_info['readable'] = os.access(vector_store_dir, os.R_OK)
                debug_info['writable'] = os.access(vector_store_dir, os.W_OK)
                
            except Exception as e:
                debug_info['directory_error'] = str(e)
        
        # Try to load the vector store
        try:
            from utils.rag_basic import load_vector_store
            vector_store = load_vector_store(vector_store_dir, embedding_model="text-embedding-3-large")
            debug_info['vector_store_loaded'] = vector_store is not None
            debug_info['vector_store_type'] = type(vector_store).__name__ if vector_store else None
            
            if vector_store:
                try:
                    # For LangChain Chroma, use _collection.get() instead of get()
                    if hasattr(vector_store, '_collection'):
                        collection_info = vector_store._collection.get()
                        debug_info['document_count'] = len(collection_info['ids']) if collection_info and 'ids' in collection_info else 0
                        debug_info['collection_name'] = vector_store._collection.name if hasattr(vector_store._collection, 'name') else 'unknown'
                    else:
                        # Fallback method
                        try:
                            # Try similarity search to test if vector store works
                            results = vector_store.similarity_search("test", k=1)
                            debug_info['search_test'] = f"Success - found {len(results)} results"
                        except Exception as search_e:
                            debug_info['search_test_error'] = str(search_e)
                except Exception as e:
                    debug_info['collection_error'] = str(e)
                    
        except Exception as e:
            debug_info['load_error'] = str(e)
            debug_info['vector_store_loaded'] = False
        
        return jsonify({
            'status': 'success',
            'debug_info': debug_info
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

def generate_research_ideas(topics, num_ideas=3, model_name="gpt-4o-mini", temperature=0.5):
    """
    Generate research ideas that combine multiple topics.
    
    Args:
        topics (list): List of topics to combine for research ideas
        num_ideas (int): Number of ideas to generate
        model_name (str): Name of the OpenAI model to use
        temperature (float): Creativity parameter (0.0-1.0)
        
    Returns:
        list: A list of generated research ideas
    """
    # Combine topics into a single string
    combined_topic = ", ".join(topics) if isinstance(topics, list) else topics
    
    # Initialize the output parser
    output_parser = CommaSeparatedListOutputParser()
    
    # Create a prompt template
    template = """
    Generate {num_ideas} unique and innovative research directions based on the {topic}.
    IMPORTANT: 
    1. Each idea should point to a different research direction based on user's original idea.
    2. Be creative and think about unexplored angles where these fields intersect.
    3. Each idea should be a single sentence without any punctuation.
    
    {format_instructions}
    """
    
    prompt = PromptTemplate(
        template=template,
        input_variables=["topic", "num_ideas"],
        partial_variables={"format_instructions": output_parser.get_format_instructions()}
    )
    
    # Initialize the LLM
    llm = ChatOpenAI(model=model_name, temperature=temperature)
    
    # Create the chain
    chain = prompt | llm | output_parser
    
    # Generate ideas
    try:
        ideas = chain.invoke({"topic": combined_topic, "num_ideas": num_ideas})
        
        # Process the ideas to remove any numbering
        ideas_list = []
        if isinstance(ideas, list):
            for idea in ideas:
                # Convert to string and strip whitespace
                idea_text = str(idea).strip()
                # Remove numbering patterns like "1." or "1)" or "1 -" at the beginning
                idea_text = re.sub(r'^\d+[\.\)\-:]?\s*', '', idea_text)
                ideas_list.append(idea_text)
        # else:
        #     # If for some reason we got a string, try to split it (fallback)
        #     for item in str(ideas).split(','):
        #         item_text = item.strip()
        #         # Remove numbering patterns
        #         item_text = re.sub(r'^\d+[\.\)\-:]?\s*', '', item_text)
        #         ideas_list.append(item_text)
        
        print(f"Generated {len(ideas_list)} ideas: {ideas_list}")
        
    except Exception as e:
        print(f"Error in idea generation: {e}")
        ideas_list = []
    # ideas_list = [idea.strip() for idea in ideas]
    
    return ideas_list, combined_topic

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
        # Here we're simply using the query as is, or splitting by commas if needed
        topics = [topic.strip() for topic in query.split(',')] if ',' in query else query
        
        print(f"Generating ideas for topics: {topics}")
        
        # Generate research ideas
        ideas, combined_topic = generate_research_ideas(
            topics=topics,
            num_ideas=3,
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
            temperature=0.7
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
    
    # # Sort by year in descending order (newest first)
    # # For papers with same year, sort by citations in descending order
    # sorted_results = sorted(
    #     deduplicated_results,
    #     key=lambda p: (
    #         # Try to convert year to int, default to 0 if not possible
    #         int(p.get('Year', 0)) if str(p.get('Year', '')).isdigit() else 0,
    #         # Use citation count as secondary sort key
    #         int(p.get('Citations', 0)) if str(p.get('Citations', '')).isdigit() else 0
    #     ),
    #     reverse=True  # Descending order (newest and most cited first)
    # )
    
    return deduplicated_results

def auto_search_and_process_papers(query, limit=2, evaluation_criteria=None):
    """
    Automatically search for and process the top N papers related to the query.
    Fully leverages existing duplicate detection in all pipeline stages.
    """
    try:
        print(f"🔍 Auto-searching for top {limit} papers for query: '{query}'")
        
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
                        model_name="gpt-4o-mini",
                        temperature=0.7
                    )
                    
                    if targeted_query and targeted_query != query and len(targeted_query) > 10:
                        search_query = targeted_query
                        query_expanded = True
                        print(f"✅ Using targeted search query")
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
        
        print(f"📄 Auto-selected {len(selected_papers)} papers:")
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


# Update the search_papers function in app.py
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
    
    try:
        # Search arXiv if requested
        if source in ['arxiv', 'both']:
            arxiv_search = ArXivSearch()
            arxiv_papers = arxiv_search.search_papers(query, limit=limit)
            arxiv_formatted = arxiv_search.format_results(arxiv_papers)
            
            for paper in arxiv_formatted:
                paper['source'] = 'arxiv'
                results.append(paper)
                
        # Search Semantic Scholar if requested
        if source in ['semantic', 'both']:
            S2_api_key = os.environ.get("S2_API_KEY")
            sem_search = SemanticScholarSearch(api_key=S2_api_key)
            sem_papers = sem_search.search_papers(query, limit=limit)
            sem_formatted = sem_search.format_results(sem_papers)
            
            for paper in sem_formatted:
                paper['source'] = 'semantic_scholar'
                results.append(paper)
        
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
        # vector_store_dir = get_vector_store_path()
        
        # Ensure directories exist
        os.makedirs(download_dir, exist_ok=True)
        os.makedirs(processed_dir, exist_ok=True)
        os.makedirs(vector_store_dir, exist_ok=True)
        
        ## Download papers
        print(f"Downloading {len(papers)} papers...")
        downloaded = download_papers_with_metadata(papers, save_dir=download_dir)    
        print(f"Downloaded {len(downloaded)} papers")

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
        
        return jsonify({
            'status': 'success',
            'download_message': f'{len(downloaded)} papers downloaded successfully',
            'process_message': f'Successfully processed {len(documents)} chunks and updated vector store',
            'downloaded_count': len(downloaded),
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
    specific_file_ids = data.get('specific_file_ids', [])  # Change from specific_file_id
    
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
        literature_synthesis = rag_system.generate_single_research_output(
            query=query,
            prompt_type="literature_exploration",
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
            user_instruction=instruction,
            temperature=0.6,
            top_k=10,
            word_limit=250,
            use_web_search=True,
            specific_file_ids=specific_file_ids
        )
        
        return jsonify({
            'status': 'success',
            'synthesis': literature_synthesis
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
    literature = data.get('literature', '')  # Optional, can be empty
    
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
        research_questions = rag_system.generate_single_research_output(
            query=query,
            prompt_type="research_goals",
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
            user_instruction=instruction,
            literature=literature,
            temperature=0.6,
            top_k=10,
            word_limit=100,
            use_web_search=False,
            specific_file_ids=specific_file_ids
        )
        
        return jsonify({
            'status': 'success',
            'research questions': research_questions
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
    literature = data.get('literature', '')  # Optional, can be empty
    researchgoals = data.get('research_goals', '')  # Optional, can be empty
    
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
        study_plan = rag_system.generate_single_research_output(
            query=query,
            prompt_type="study_plan",
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
            user_instruction=instruction,
            literature=literature,
            research_questions=researchgoals,
            temperature=0.6,
            top_k=10,
            word_limit=200,
            use_web_search=False,
            specific_file_ids=specific_file_ids
        )
        
        return jsonify({
            'status': 'success',
            'study plan': study_plan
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
        
# Modified /api/evaluate route in app.py
@app.route('/api/evaluate', methods=['POST'])
def evaluate_research():
    data = request.json
    research_data = data.get('researchData', {})
    criteria = data.get('criteria', [])
    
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
        
        # Format criteria list for the prompt
        criteria_text = ""
        for criterion in criteria:
            criteria_text += f"- {criterion['name']}: {criterion['description']}\n"
        
        # Initialize the Claude model through LangChain
        model = ChatAnthropic(
            model="claude-3-5-sonnet-20240620",
            anthropic_api_key=api_key,
            temperature=0.7,
            max_tokens=4000
        )
        
        # Set up a JSON output parser
        parser = JsonOutputParser()
        
        # Create a prompt template for strengths and limitations
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", "You are an expert in evaluating research and are known for your critical judgment, high standard, and constructive feedback on research ideas. You set a high bar for originality, rigor, and relevance. Your responses must be in valid JSON format."),
            ("user", """
            Evaluate the following research proposal based on the provided criteria:

            # Research Summary
            
            ## Research Idea
            {research_idea}
            
            ## Literature Synthesis
            {literature_synthesis}
            
            ## Research Goals
            {research_goals}
            
            ## Study Plan
            {study_plan}
            
            # Evaluation Criteria
            {criteria_text}
            
            For each criterion, provide one critical reflections:
            
            Important instructions:
            1. Provide a brief and concise analysis of the research proposal based on the criterion
            2. Include both strengths and limitations
            
            Return your evaluation as a JSON object with the following structure:
            {{
                "evaluations": [
                    {{
                        "criteriaId": 1,
                        "reflections": ["Detailed reflection 1", "Detailed reflection 2", ...],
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
        evaluation_results = chain.invoke({
            "research_idea": research_idea,
            "literature_synthesis": literature_synthesis,
            "research_goals": research_goals,
            "study_plan": study_plan,
            "criteria_text": criteria_text
        })
        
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
        auto_search_results = auto_search_and_process_papers(query, limit=2)
        
        # Initialize RAG system
        vector_store_dir = os.path.join(base_path, 'vector_store')
        # vector_store_dir = get_vector_store_path()
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=vector_store_dir)
        
        word_limits = {
            "literature_exploration": 250,
            "research_goals": 100,
            "study_plan": 200
        }
        
        results = rag_system.run_research_pipeline(
            query=query,
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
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
            "study_plan": 200
        }
        
        results = rag_system.run_research_pipeline(
            query=query,
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
            temperature=0.5,
            top_k=10,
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
            'study_plan': results["study_plan"]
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
                model_name="gpt-4o-mini",
                temperature=0.7
            )
            
            print(f"✅ Generated improved research idea: '{improved_idea}'")
        else:
            print(f"🔄 Using original research idea as requested")
            
        # Add Auto-search for latest papers before synthesis
        print(f"🔍 Step 0: Auto-searching for latest papers related to: '{improved_idea}'")
        auto_search_results = auto_search_and_process_papers(improved_idea, limit=2)
        
        # Now use the improved idea as the query for the research pipeline
        word_limits = {
            "literature_exploration": 250,
            "research_goals": 100,
            "study_plan": 200
        }
        
        # Generate refined research using the new idea as the query
        results = rag_system.run_research_pipeline(
            query=improved_idea,  # Use the improved idea as the query
            model_name="gpt-4o-mini",
            # model_name="gpt-4.1-nano",
            temperature=0.5,
            top_k=10,
            word_limit=word_limits,
            use_web_search=True,
            specific_file_ids=specific_file_ids,
            evaluation_criteria=evaluation_criteria,
            current_research=current_research,
            generate_new_idea=False  # We already generated the new idea
        )
        
        response_data = {
            'status': 'success',
            'new_research_idea': improved_idea,  # Always include the new idea
            'literature': results.get("literature_exploration", ""),
            'research_goals': results.get("research_goals", ""),
            'study_plan': results.get("study_plan", ""),
            "auto_search_info": auto_search_results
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
        
# generate new criteria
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
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
        # llm = ChatOpenAI(model="gpt-4.1-nano", temperature=0.7)
        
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
 
# API endpoint for generating more reflections       
@app.route('/api/generate_more_reflections', methods=['POST'])
def generate_more_reflections():
    data = request.json
    research_data = data.get('researchData', {})
    criterion = data.get('criterion', {})
    existing_reflections = data.get('existingReflections', [])
    
    # Extract research components
    research_idea = research_data.get('researchIdea', '')
    literature_synthesis = research_data.get('literatureSynthesis', '')
    research_goals = research_data.get('researchGoals', '')
    study_plan = research_data.get('studyPlan', '')
    
    if not criterion or not research_idea:
        return jsonify({
            'status': 'error',
            'message': 'Missing required data: criterion and research idea are required'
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
            model="claude-3-5-sonnet-20240620",
            anthropic_api_key=api_key,
            temperature=0.5,
            max_tokens=4000
        )
        
        # Set up a JSON output parser
        parser = JsonOutputParser()
        
        # Format existing reflections for the prompt
        existing_reflections_text = ""
        for reflection in existing_reflections:
            existing_reflections_text += f"- {reflection}\n"
        
        # Create a prompt template for additional reflections
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", "You are an expert in evaluating research and are known for your critical judgment, high standard, and constructive feedback on research ideas. You set a high bar for originality, rigor, and relevance. Your responses must be in valid JSON format."),
            ("user", """
            I need additional critical reflections for a research proposal based on a specific criterion.
            
            # Research Summary
            
            ## Research Idea
            {research_idea}
            
            ## Literature Synthesis
            {literature_synthesis}
            
            ## Research Goals
            {research_goals}
            
            ## Study Plan
            {study_plan}
            
            # Criterion to Evaluate
            {criterion_name}: {criterion_description}
            
            # Existing Reflections (DO NOT DUPLICATE THESE)
            {existing_reflections_text}
            
            Please provide 1-2 NEW critical reflections that:
            1. Are different from the existing reflections
            2. Provide short and concise analysis of the research proposal based on the criterion
            3. Explore different aspects or angles not covered in existing reflections
            4. Include both strengths and limitations
            
            Return your reflections as a JSON array:
            {{
                "reflections": [
                    "Detailed reflection 1",
                    "Detailed reflection 2",
                    "Detailed reflection 3"
                ]
            }}
            
            Only return valid JSON. Do not include any other text in your response.
            """)
        ])
        
        # Create the LangChain pipeline
        chain = prompt_template | model | parser
        
        # Run the chain
        additional_reflections = chain.invoke({
            "research_idea": research_idea,
            "literature_synthesis": literature_synthesis,
            "research_goals": research_goals,
            "study_plan": study_plan,
            "criterion_name": criterion.get('name', ''),
            "criterion_description": criterion.get('description', ''),
            "existing_reflections_text": existing_reflections_text
        })
        
        return jsonify({
            'status': 'success',
            'reflections': additional_reflections.get('reflections', [])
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

# API endpoint for generating improvements based on user feedback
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
            model="claude-3-5-sonnet-20240620",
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

if __name__ == '__main__':
    # Check if OPENAI_API_KEY environment variable is set
    if 'OPENAI_API_KEY' not in os.environ:
        print("Warning: OPENAI_API_KEY environment variable is not found in environment or .env file.")
        print("Please make sure you have a .env file with your OPENAI_API_KEY.")
    else:
        print("OPENAI_API_KEY found. Ready to generate research ideas!")
    
    app.run(debug=True, port=5000)