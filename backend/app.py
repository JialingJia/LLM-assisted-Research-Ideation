import hmac
import os
import re
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from functools import wraps

from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from werkzeug.exceptions import HTTPException

from utils.llm import CHAT_MODEL, EVAL_MODEL, make_llm
from utils.openalex import OpenAlexSearch
from utils.arxiv_search import ArXivSearch
from utils.download_papers import download_papers_with_metadata
from utils.preprocess import make_abstract_chunk, process_papers_with_metadata
from utils.publications import is_published_venue
from utils.rag_basic import load_processed_chunks, load_vector_store, update_vector_store
from utils.logging import log_rag_operation, get_logs, clear_logs
from rag_research_with_ids import ImprovedResearchRAGSystem, SimpleResearchRAG

# Load environment variables from .env file
load_dotenv()

# Using relative path to the frontend build directory
REACT_BUILD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'frontend', 'dist'))
app = Flask(__name__, static_folder=REACT_BUILD_DIR)

# DATA_DIR holds the paper library's files. The index is built from them, so it can sit on
# temporary storage (INDEX_DIR); SQLite doesn't work reliably on a mounted storage bucket.
DATA_DIR = os.environ.get('DATA_DIR') or os.getcwd()
VECTOR_STORE_DIR = os.environ.get('INDEX_DIR') or os.path.join(DATA_DIR, 'vector_store')
PAPERS_DIR = os.path.join(DATA_DIR, 'new_papers')
CHUNKS_DIR = os.path.join(DATA_DIR, 'new_chunks')
for directory in (VECTOR_STORE_DIR, PAPERS_DIR, CHUNKS_DIR):
    os.makedirs(directory, exist_ok=True)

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
CORS(app, origins=["http://localhost:5173", "http://localhost:3000", 
                    "http://127.0.0.1:5173", "http://127.0.0.1:5000"])

@app.before_request
def require_password():
    """When APP_PASSWORD is set, ask for it (any user name), as each draft costs money."""
    password = os.environ.get('APP_PASSWORD')
    if not password or request.path == '/api/health' or request.method == 'OPTIONS':
        return None
    given = request.authorization.password if request.authorization else None
    if given and hmac.compare_digest(given.encode(), password.encode()):
        return None
    return Response('Password required', 401, {'WWW-Authenticate': 'Basic realm="ScholarQA"'})

# HELPER FUNCTIONS
def fail(message, code=400):
    return jsonify({'status': 'error', 'message': message}), code

def errors_as_json(action):
    """Turn an unexpected error in an endpoint into a logged traceback and a JSON 500."""
    def decorate(endpoint):
        @wraps(endpoint)
        def wrapper(*args, **kwargs):
            try:
                return endpoint(*args, **kwargs)
            except HTTPException:
                raise
            except Exception as e:
                traceback.print_exc()
                return fail(f'Error {action}: {e}', 500)
        return wrapper
    return decorate

def search_sources(query, limit, source='both'):
    """Search OpenAlex and/or arXiv and return the papers without duplicates."""
    searches = {'openalex': OpenAlexSearch, 'arxiv': ArXivSearch}
    names = [name for name in searches if source in (name, 'both')]
    
    def run(name):
        search = searches[name]()
        return search.format_results(search.search_papers(query, limit=limit))
    
    papers, errors = [], []
    with ThreadPoolExecutor(len(searches)) as pool:
        for name, result in [(name, pool.submit(run, name)) for name in names]:
            try:
                found = result.result()
            except Exception as e:
                log_rag_operation(f"❌ {name} search failed: {e}", level='ERROR')
                errors.append(e)
                continue
            for paper in found:
                paper['source'] = name
                paper['Abstract'] = paper.get('Abstract') or "Abstract not available"
                papers.append(paper)
    if errors and not papers:
        raise errors[0]
    return deduplicate_papers(papers)

def process_new_papers():
    """Split newly downloaded papers into chunks for the vector store."""
    return process_papers_with_metadata(
        pdf_dir=PAPERS_DIR,
        output_dir=CHUNKS_DIR,
        chunk_size=400,  # tokens
        chunk_overlap=50,
        structure_aware=True
    )

def open_library():
    vector_store = load_vector_store(VECTOR_STORE_DIR)
    if vector_store is None:
        raise ValueError(f"Could not load vector store from {VECTOR_STORE_DIR}")
    return vector_store

if os.environ.get('INDEX_DIR'):
    # Build the index while the first visitor is still typing
    threading.Thread(target=open_library, daemon=True).start()

# Downloading and splitting share record files, so only one request does it at a time
library_files_lock = threading.Lock()

def add_papers_to_library(papers, time_limit=60):
    """
    Download papers and make sure their text is in the vector store, including papers
    that were downloaded before but never added. Returns (all paper records, new chunks).
    """
    vector_store = open_library()
    with library_files_lock:
        records, _ = download_papers_with_metadata(papers, save_dir=PAPERS_DIR, time_limit=time_limit)
        new_chunks = process_new_papers()
        chunks = load_processed_chunks(CHUNKS_DIR)
    
    titles = {paper.get('Title') for paper in papers} - {None, ''}
    urls = {paper.get('URL') for paper in papers} - {None, ''}
    wanted = [
        chunk for chunk in chunks
        if chunk.metadata.get('title') in titles or chunk.metadata.get('url') in urls
    ]
    update_vector_store(vector_store, new_chunks + wanted)
    return records, new_chunks

def add_papers_in_background(papers):
    def run():
        try:
            add_papers_to_library(papers, time_limit=180)
            log_rag_operation("📚 The full text of the new papers is now in the library")
        except Exception as e:
            log_rag_operation(f"❌ Could not add the new papers' full text: {e}", level='ERROR')
            traceback.print_exc()
    threading.Thread(target=run, daemon=True).start()

def add_abstracts(papers):
    """
    Make papers usable right away through their abstracts. Returns the papers new to the
    library, and those without their full text yet (also ones left over from an interrupted run).
    """
    vector_store = open_library()
    titles = [paper['Title'] for paper in papers]
    rows = vector_store.get(where={'title': {'$in': titles}})['metadatas']
    known = {row['title'] for row in rows}
    # Chunks made from a downloaded file have its path as source; early abstracts have the URL
    processed = {row['title'] for row in rows if '/new_papers/' in row['source']}
    new_papers = [paper for paper in papers if paper['Title'] not in known]
    update_vector_store(vector_store, [
        make_abstract_chunk(paper.get('URL') or paper['Title'], {
            'title': paper['Title'],
            'url': paper.get('URL') or '',
            'authors': paper.get('Authors', ''),
            'year': paper.get('Year', ''),
            'citations': paper.get('Citations', ''),
            'venue': paper.get('Venue', ''),
            'abstract': paper['Abstract']
        })
        for paper in new_papers if paper['Abstract'] != "Abstract not available"
    ])
    return new_papers, [paper for paper in papers if paper['Title'] not in processed]

def deduplicate_papers(results):
    """
    Deduplicate paper results by title, keeping their order.
    When duplicates are found, prefer the arXiv version, but keep the venue it was published in.
    
    Args:
        results (list): Combined list of papers from different sources
        
    Returns:
        list: Deduplicated list of papers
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
                if is_published_venue(existing_paper.get('Venue')):
                    paper['Venue'] = existing_paper['Venue']
                unique_papers[title] = paper
            elif existing_paper.get('source') == paper.get('source'):
                # If both from same source, keep the one with more info (e.g., has a URL)
                if not existing_paper.get('URL') and paper.get('URL'):
                    unique_papers[title] = paper
    
    return list(unique_papers.values())

def shorten_search_query(query):
    """
    Turn a long research idea into a few search terms: paper search engines match
    words, so a full sentence finds little. Short queries are returned as they are.
    """
    if len(query.split()) <= 8:
        return query
    try:
        response = make_llm(temperature=0, max_tokens=50, timeout=15).invoke([
            ("system", "You write search queries for academic paper search engines."),
            ("user", "Write one search query of 3 to 6 words that finds the papers most relevant to this "
                     "research idea. Use the standard terms that would appear in titles and abstracts. "
                     "No quotation marks, punctuation or operators such as AND. Reply with the query only.\n\n"
                     f"Research idea: {query}")
        ])
        lines = response.content.strip().splitlines()
        terms = re.sub(r"[^\w\s-]", " ", lines[0]).split() if lines else []
        # Anything longer isn't the search query that was asked for
        if 2 <= len(terms) <= 10:
            return " ".join(terms)
    except Exception as e:
        log_rag_operation(f"⚠️ Could not shorten the search query: {e}", level='WARNING')
    return query

def auto_search_and_process_papers(query, limit=2, evaluation_criteria=None):
    """
    Find the top N papers for the query and add the new ones' abstracts to the library.
    Returns the summary for the response, and the papers whose full text is still to be added.
    """
    try:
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
                print("🎯 Using improvement-based query expansion...")
                
                try:
                    rag_system = ImprovedResearchRAGSystem(vector_store_dir=VECTOR_STORE_DIR)
                    
                    # Generate single targeted search query
                    targeted_query = rag_system._generate_targeted_search_query(
                        query=query,
                        evaluation_criteria=evaluation_criteria,
                        model_name=CHAT_MODEL,
                        temperature=0.5
                    )
                    
                    if targeted_query and targeted_query != query and len(targeted_query) > 10:
                        search_query = targeted_query
                        query_expanded = True
                        print("✅ Using targeted search query:", search_query)
                    else:
                        print("⚠️ Query expansion didn't improve query, using original")
                        
                except Exception as e:
                    print(f"⚠️ Query expansion error: {e}, using original query")
            else:
                print("ℹ️ No improvements found in criteria, using original query")
        
        if not query_expanded:
            search_query = shorten_search_query(query)
        log_rag_operation(f"🔍 Searching for papers with: '{search_query}'")
            
        # Step 1: Search for papers from both sources
        # A thesis would add hundreds of chunks; people can still pick one from the search panel
        papers = [paper for paper in search_sources(search_query, limit * 2) if not paper.get('IsThesis')]
        
        if not papers:
            return {
                'message': 'No recent papers found for this topic',
                'found_papers': 0,
                'new_papers': []
            }, []
        
        # Step 2: Select top papers
        selected_papers = papers[:limit]
        
        log_rag_operation(f"📄 Auto-selected {len(selected_papers)} papers")
        for i, paper in enumerate(selected_papers, 1):
            title = paper.get('Title', 'Unknown')[:60]
            year = paper.get('Year', 'N/A')
            print(f"  {i}. {title}... ({year})")
        
        # Step 3: The abstracts are enough to draft from; the full text is added afterwards
        new_papers, unprocessed_papers = add_abstracts(selected_papers)
        if new_papers:
            message = f"Added {len(new_papers)} new papers; their full text is being added in the background"
        else:
            message = "The most recent relevant papers have been incorporated in the database"
        
        return {
            'message': message,
            'found_papers': len(new_papers),
            'new_papers': [
                {'title': paper['Title'], 'authors': paper.get('Authors', ''), 'years': paper.get('Year', '')}
                for paper in new_papers
            ]
        }, unprocessed_papers
        
    except Exception as e:
        print(f"❌ Error in auto-search: {e}")
        traceback.print_exc()
        return {
            'message': f'Auto-search encountered an issue: {str(e)}',
            'found_papers': 0, 
            'new_papers': []
        }, []

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy"})

@app.route('/api/generate', methods=['POST'])
@errors_as_json('generating research ideas')
def generate_research():
    data = request.json
    query = data.get('query', '')
    
    if not query:
        return fail('No research scope provided')
    
    # Initialize SimpleResearchRAG
    rag_system = SimpleResearchRAG(vector_store_dir=VECTOR_STORE_DIR)
    
    # Generate ideas using RAG-enhanced method
    ideas, combined_topic = rag_system.generate_research_ideas(
        topics=query,
        num_ideas=3,
        model_name=CHAT_MODEL,
        temperature=0.5,
        top_k=10,
        use_web_search=True
    )
    
    return jsonify({
        'status': 'success',
        'combined_topic': combined_topic,
        'ideas': ideas
    })

@app.route('/api/search', methods=['POST'])
@errors_as_json('searching papers')
def search_papers():
    data = request.json
    query = data.get('query', '')
    source = data.get('source', 'both')  # 'openalex', 'arxiv', or 'both'
    limit = data.get('limit', 10)
    
    if not query:
        return fail('No search query provided')
    
    log_rag_operation("🔍 Searching relevant papers...")
    return jsonify({
        'status': 'success',
        'results': search_sources(query, limit, source)
    })

@app.route('/api/download', methods=['POST'])
@errors_as_json('processing papers')
def download_papers():
    data = request.json
    papers = data.get('papers', [])
    
    if not papers:
        return fail('No papers provided for download')
        
    # Papers people pick are read in full before this returns
    downloaded_items, documents = add_papers_to_library(papers)
    
    # Count how many were PDFs vs abstract-only
    pdf_count = sum(1 for item in downloaded_items if item.get('file_path', '').endswith('.pdf'))
    abstract_only_count = sum(1 for item in downloaded_items 
                           if item.get('file_path', '').endswith('_abstract_only.json'))
    
    print(f"Downloaded {pdf_count} PDFs and created {abstract_only_count} abstract-only records")

    
    total_processed = pdf_count + abstract_only_count
    return jsonify({
        'status': 'success',
        'download_message': f'Processed {total_processed} papers ({pdf_count} PDFs, {abstract_only_count} abstracts)',
        'process_message': f'Successfully processed {len(documents)} chunks and updated vector store',
        'downloaded_count': total_processed,
        'pdf_count': pdf_count,
        'abstract_count': abstract_only_count,
        'chunks_count': len(documents)
    })

def write_section(prompt_type, result_key, top_k, word_limit):
    """Rewrite one proposal section from the request's query, instruction and current sections."""
    data = request.json
    query = data.get('query', '')
    
    if not query:
        return fail('No research query provided')
    
    rag_system = ImprovedResearchRAGSystem(vector_store_dir=VECTOR_STORE_DIR)
    text, url_mapping = rag_system.generate_single_research_output(
        query=query,
        prompt_type=prompt_type,
        user_instruction=data.get('instruction', ''),
        literature=data.get('literature', ''),
        research_questions=data.get('research_goals', ''),
        study_plan=data.get('study_plan', ''),
        temperature=0.5,
        top_k=top_k,
        word_limit=word_limit,
        use_web_search=True,
        specific_file_ids=data.get('specific_file_ids', [])
    )
    
    return jsonify({
        'status': 'success',
        result_key: text,
        'url_mapping': url_mapping
    })

@app.route('/api/synthesize', methods=['POST'])
@errors_as_json('generating synthesis')
def generate_synthesis():
    return write_section('literature_exploration', 'synthesis', top_k=10, word_limit=250)

@app.route('/api/questions', methods=['POST'])
@errors_as_json('generating research questions')
def generate_questions():
    return write_section('research_goals', 'research questions', top_k=2, word_limit=150)

@app.route('/api/plan', methods=['POST'])
@errors_as_json('generating study plan')
def generate_plan():
    return write_section('study_plan', 'study plan', top_k=10, word_limit=300)

@app.route('/api/evaluate', methods=['POST'])
@errors_as_json('performing evaluation')
def evaluate_research():
    data = request.json
    research_data = data.get('researchData', {})
    criteria = data.get('criteria', [])
    
    if not criteria or not research_data.get('researchIdea', ''):
        return fail('Missing required data: criteria and research idea are required')
    
    # Initialize SimpleResearchRAG
    rag_system = SimpleResearchRAG(vector_store_dir=VECTOR_STORE_DIR)
    
    # Perform RAG-enhanced evaluation
    evaluation_results = rag_system.evaluate_research(
        research_data=research_data,
        criteria=criteria,
        model_name=EVAL_MODEL,
        temperature=1,
        top_k=4,
        use_web_search=False
    )
    
    return jsonify({
        'status': 'success',
        'evaluation': evaluation_results
    })


def write_proposal(query, data, top_k, research_goals_words=100, find_papers=None):
    """Write or revise a full proposal and return its sections for the response."""
    rag_system = ImprovedResearchRAGSystem(vector_store_dir=VECTOR_STORE_DIR)
    results = rag_system.run_research_pipeline(
        query=query,
        temperature=0.5,
        top_k=top_k,
        word_limit={
            "literature_exploration": 250,
            "research_goals": research_goals_words,
            "study_plan": 300
        },
        use_web_search=True,
        specific_file_ids=data.get('specific_file_ids', []),
        evaluation_criteria=data.get('evaluation_criteria'),
        current_research=data.get('current_research'),
        find_papers=find_papers
    )
    return {
        'status': 'success',
        'literature': results["literature_exploration"],
        'research_goals': results["research_goals"],
        'study_plan': results["study_plan"],
        'url_mapping': results["url_mapping"]
    }

def search_and_write_proposal(query, data, top_k, research_goals_words=100, evaluation_criteria=None):
    """Write a proposal that can draw on the latest papers on the topic."""
    search_info, unprocessed_papers = auto_search_and_process_papers(query, limit=8, evaluation_criteria=evaluation_criteria)
    
    def find_papers(search_query):
        """Let the search agent look for more papers. Returns the titles found."""
        papers = [paper for paper in search_sources(search_query, 10) if not paper.get('IsThesis')][:5]
        new_papers, unprocessed = add_abstracts(papers)
        pending = {paper['Title'] for paper in unprocessed_papers}
        unprocessed_papers.extend(paper for paper in unprocessed if paper['Title'] not in pending)
        if new_papers:
            search_info['new_papers'] += [
                {'title': paper['Title'], 'authors': paper.get('Authors', ''), 'years': paper.get('Year', '')}
                for paper in new_papers
            ]
            search_info['found_papers'] = len(search_info['new_papers'])
            search_info['message'] = f"Added {search_info['found_papers']} new papers; their full text is being added in the background"
        return [paper['Title'] for paper in papers]
    
    try:
        proposal = write_proposal(query, data, top_k, research_goals_words, find_papers)
    finally:
        # Only start now, so that the downloads don't slow down the draft
        if unprocessed_papers:
            add_papers_in_background(unprocessed_papers)
    return {**proposal, 'auto_search_info': search_info}

@app.route('/api/research_pipeline', methods=['POST'])
@errors_as_json('generating synthesis')
def run_pipeline():
    data = request.json
    query = data.get('query', '')
    
    if not query:
        return fail('No research query provided')
    
    return jsonify(search_and_write_proposal(query, data, top_k=10))

@app.route('/api/research_pipeline_with_selected_search', methods=['POST'])
@errors_as_json('generating synthesis')
def run_pipeline_with_selected_search():
    data = request.json
    query = data.get('query', '')
    
    if not query:
        return fail('No research query provided')
    
    return jsonify(write_proposal(query, data, top_k=5))

@app.route('/api/research_refine', methods=['POST'])
@errors_as_json('refining research')
def refine_research():
    data = request.json
    query = data.get('query', '')
    current_research = data.setdefault('current_research', {})
    evaluation_criteria = data.setdefault('evaluation_criteria', [])
    
    if not query:
        return fail('No research query provided')
    
    if data.get('generate_new_idea', True):
        rag_system = ImprovedResearchRAGSystem(vector_store_dir=VECTOR_STORE_DIR)
        query = rag_system.generate_improved_research_idea(
            query=query,
            evaluation_criteria=evaluation_criteria,
            current_research_idea=current_research.get('research_idea', ''),
            temperature=0.5
        )
        print(f"✅ Generated improved research idea: '{query}'")
    
    proposal = search_and_write_proposal(
        query, data, top_k=8, research_goals_words=150, evaluation_criteria=evaluation_criteria
    )
    return jsonify({**proposal, 'new_research_idea': query})

@app.route('/api/generate_criteria', methods=['POST'])
@errors_as_json('generating criteria')
def generate_criteria():
    data = request.json
    existing_criteria = data.get('existing_criteria', [])
    research_idea = data.get('research_idea', '')
    
    if not existing_criteria:
        return fail('No existing criteria provided')
    
    # Initialize LLM
    llm = make_llm(temperature=0.5)
    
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

@app.route('/api/generate_more_reflections', methods=['POST'])
@errors_as_json('generating additional reflections')
def generate_more_reflections():
    data = request.json
    research_data = data.get('researchData', {})
    criterion = data.get('criterion', {})
    existing_reflections = data.get('existingReflections', [])
    
    if not criterion or not research_data.get('researchIdea', ''):
        return fail('Missing required data: criterion and research idea are required')
    
    # Initialize SimpleResearchRAG
    rag_system = SimpleResearchRAG(vector_store_dir=VECTOR_STORE_DIR)
    
    # Generate additional reflections using RAG
    additional_reflections = rag_system.generate_more_reflections(
        research_data=research_data,
        criterion=criterion,
        existing_reflections=existing_reflections,
        model_name=EVAL_MODEL,
        temperature=1,
        top_k=6,
        use_web_search=False
    )
    
    return jsonify({
        'status': 'success',
        'reflections': additional_reflections
    })

@app.route('/api/generate_improvements', methods=['POST'])
@errors_as_json('generating improvements')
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
        return fail('Missing required data: criteria and research idea are required')
    
    model = make_llm(
        model=EVAL_MODEL,
        temperature=1,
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

@app.route('/api/revise_text', methods=['POST'])
@errors_as_json('revising text')
def revise_text():
    data = request.json
    selected_text = data.get('selected_text', '')
    instruction = data.get('instruction', '')
    is_cursor_only = data.get('is_cursor_only', False)
    section_type = data.get('section_type', 'literature')
    research_idea = data.get('research_idea', '')
    section_content = data.get('section_content', '')
    
    if not instruction:
        return fail('No instruction provided')
    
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
    
    # Pass the text as is; in a prompt template, braces in it would be read as variables
    response = make_llm(temperature=0.5, max_tokens=2000).invoke([
        ("system", (
            "You are a helpful research assistant that helps researchers revise their documents. "
            "Your answer goes straight into the document: return only the new text, with no introduction, "
            "comments, options or surrounding quotation marks."
        )),
        ("user", prompt)
    ])
    
    return jsonify({
        'status': 'success',
        'revised_text': response.content,
        'success': True
    })

@app.route('/api/logs', methods=['GET'])
def get_rag_logs():
    """Return recent RAG operation logs."""
    return jsonify({
        'status': 'success',
        'logs': get_logs(request.args.get('limit', type=int))
    })

@app.route('/api/logs/clear', methods=['DELETE'])
def clear_rag_logs():
    """Clear all RAG operation logs."""
    clear_logs()
    return jsonify({
        'status': 'success',
        'message': 'Logs cleared successfully'
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)