from typing import Literal, Optional, Dict, List
import re
from concurrent.futures import ThreadPoolExecutor
from langchain_core.documents import Document
from langchain_core.messages import SystemMessage
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from utils.logging import log_rag_operation
from utils.search_agent import find_passages
from utils.llm import CHAT_MODEL, EVAL_MODEL, make_llm

# Import necessary functions from the cleaned RAG module
from utils.rag_basic import (
    load_vector_store,
    retrieve_and_prepare_citations_with_ids,
    process_citation_with_ids,
    perform_web_search
)

# Import research prompts
from utils.updatedPrompts import (
    RESEARCH_PROMPTS,
    get_rag_research_evaluation_prompt,
    get_rag_research_ideas_prompt,
    get_rag_more_reflections_prompt
)

PromptType = Literal["literature_exploration", "research_goals", "study_plan"]

# Proposal sections in writing order, with the prompt variable that holds each one's text
SECTIONS = {
    "literature_exploration": "literature",
    "research_goals": "research_questions",
    "study_plan": "study_plan"
}

def writing_rules(idea: str) -> SystemMessage:
    """Keeps the text in the user's language and free of remarks that don't belong in the document."""
    return SystemMessage(
        "You write research proposals. Always write in the same language as the research idea, "
        "whatever the language of the sources and earlier drafts. Return only the text of the section, "
        f"without a heading that repeats its name and without comments.\n\nResearch idea: {idea}"
    )

class ImprovedResearchRAGSystem:
    """
    A class to manage Research RAG operations using a single retrieval operation
    for all research components. Updated to use citation_id based citations.
    """
    
    def __init__(
        self,
        vector_store_dir: str = "vector_store"
    ):
        """
        Initialize the ImprovedResearchRAGSystem using a pre-built vector store.
        
        Args:
            vector_store_dir: Directory containing the persisted vector store
        """
        # Load the pre-built vector store
        self.vector_store = load_vector_store(
            vector_store_dir=vector_store_dir
        )
        
        if self.vector_store is None:
            raise ValueError(f"Could not load vector store from {vector_store_dir}")
        
        # Initialize LLM instances cache
        self._llm_cache: Dict[str, BaseChatModel] = {}
    
    def _get_llm(self, model_name: str, temperature: float) -> BaseChatModel:
        """
        Get or create an LLM instance with the specified parameters.
        
        Args:
            model_name: Name of the language model to use
            temperature: Temperature for generation
            
        Returns:
            BaseChatModel: An LLM instance
        """
        # Create a key for the cache based on the parameters
        cache_key = f"{model_name}_{temperature}"
        
        # If we don't have this LLM configuration cached, create and cache it
        if cache_key not in self._llm_cache:
            print(f"🔄 Creating new LLM instance with model={model_name}, temp={temperature}")
            log_rag_operation(f"🔄 Creating new LLM instance with model={model_name}, temp={temperature}")
            self._llm_cache[cache_key] = make_llm(
                model=model_name,
                temperature=temperature
            )
        else:
            print(f"✓ Using cached LLM instance: {cache_key}")
            log_rag_operation(f"✓ Using cached LLM instance: {cache_key}")
            
        return self._llm_cache[cache_key]
    
    def _rewrite_query(self, query: str, model_name: str, temperature: float, user_instruction: Optional[str]) -> str:
        """
        Elaborate on the research idea in the query to improve retrieval of similar text chunks.
        
        Args:
            query: Original research idea query
            model_name: Name of the language model to use
            temperature: Temperature for generation
            user_instruction: Optional user-provided instruction to guide elaboration
            
        Returns:
            str: An elaborated version of the original query optimized for retrieving similar chunks
        """
        llm = self._get_llm(model_name, temperature)
        
        # Elaboration prompt
        elaboration_prompt = ChatPromptTemplate.from_template(
            """Your task is to write a 200 words research abstract of the following research idea to describes its motivation and impacts. Please maintain the core meaning but add depth and context. Write in the same language as the research idea.
            
            Research Idea: {query}
            
            User Guidance: {user_instruction_section}
            
            Please provide the elaborated research idea:
            """
        )
        
        elaborator = elaboration_prompt | llm | StrOutputParser()
        elaborated_query = elaborator.invoke({"query": query, "user_instruction_section": user_instruction or "Elaborate while preserving the original research direction."})
        
        # Clean up any unwanted formatting
        elaborated_query = elaborated_query.strip()
        
        print(f"🔍 Elaborated research query: '{elaborated_query}'")
        log_rag_operation(f"🔍 Elaborated research query: '{elaborated_query}'")
        
        return elaborated_query
    
    def _generate_targeted_search_query(
        self,
        query: str,
        evaluation_criteria: List[Dict],
        model_name: str = CHAT_MODEL,
        temperature: float = 0.7
        ) -> str:
        """
        Generate a single targeted search query based on evaluation criteria improvements.
        Creates simpler, more effective queries for academic search engines.
        
        Args:
            query: Original research query
            evaluation_criteria: List of evaluation criteria with improvements
            model_name: Model name to use
            temperature: Temperature for generation
            
        Returns:
            str: A single targeted search query
        """
        llm = self._get_llm(model_name, temperature)
        improvements_text = self._format_evaluation_criteria(evaluation_criteria)
        
        print("🎯 Generating targeted search query based on improvements...")
        log_rag_operation("🎯 Generating targeted search query based on improvements...")
        
        search_expansion_prompt = ChatPromptTemplate.from_template(
            """Your task is to generate ONE specific search query to find academic papers that would help address identified gaps for the research topic.

            Original Research Topic: {query}

            Identified Gaps for Improvement:
            {improvements_text} 
            
            IMPORTANT GUIDELINES:
            1. Create a simple, clean query using 2 or 3 key terms - do NOT use boolean operators like AND, OR, NOT
            2. Do NOT use quotation marks, parentheses, or special operators
            3. Focus on the core concepts plus one or two improvement areas
            4. Use standard academic keywords that would appear in titles/abstracts

            Generate only the search query (no explanation needed):"""
        )
        
        chain = search_expansion_prompt | llm | StrOutputParser()
        
        # Generate the targeted query
        try:
            targeted_query = chain.invoke({
                "query": query,
                "improvements_text": improvements_text
            })
            
            # Clean up the response
            targeted_query = targeted_query.strip().strip('"').strip("'")
            targeted_query = targeted_query.replace(" AND ", " ")
            targeted_query = targeted_query.replace(" OR ", " ")
            targeted_query = targeted_query.replace(" NOT ", " ")
            targeted_query = targeted_query.replace('"', '').replace("'", "")
            targeted_query = targeted_query.replace("(", "").replace(")", "")
            
            # Remove any extra spaces
            targeted_query = " ".join(targeted_query.split())
            
            print(f"✅ Generated targeted search query: '{targeted_query}'")
            
            return targeted_query
            
        except Exception as e:
            print(f"❌ Error generating targeted query: {e}")
            # Fallback to original query
            return query
    
    def _format_evaluation_criteria(self, evaluation_criteria: Optional[List[Dict]]) -> str:
        """
        Format evaluation criteria into a string suitable for prompts.
        
        Args:
            evaluation_criteria: List of evaluation criteria dictionaries
                
        Returns:
            str: Formatted criteria string for prompts
        """
        if not evaluation_criteria:
            return "No evaluation criteria provided."
        
        criteria_text = ""
        for criterion in evaluation_criteria:
            if criterion.get('improvements'):
                criteria_text += f"- {criterion.get('name', 'Unnamed criterion')}:\n"
                for improvement in criterion['improvements']:
                    criteria_text += f"  * {improvement}\n"
                criteria_text += "\n"
        
        if not criteria_text:
            criteria_text = "  No specific improvements selected. Provide a general refinement of the research proposal.\n"
        
        return "SELECTED IMPROVEMENTS TO INCORPORATE:\n" + criteria_text
    
    def _generate_with_context(
        self, 
        prompt_template: str,
        query: str, 
        context: str,
        required_citations: str,
        user_instruction: Optional[str] = None,
        literature: Optional[str] = None,
        research_questions: Optional[str] = None,
        study_plan: Optional[str] = None,
        word_limit: Optional[int] = None,
        model_name: str = CHAT_MODEL,
        temperature: float = 0.0,
        web_results: Optional[str] = None,
        evaluation_criteria: Optional[str] = None,
        idea: Optional[str] = None
    ) -> str:
        """
        Generate content using the provided context and template.
        
        Args:
            prompt_template: Template string for the prompt
            query: Research area or topic
            context: Retrieved context with citations
            required_citations: Formatted string of required citation IDs
            literature: Literature synthesis (optional)
            research_questions: Research questions (optional)
            word_limit: Soft limit by including a word count instruction (optional)
            model_name: Name of the language model to use
            temperature: Temperature for generation
            web_results: Results from web search (optional)
            evaluation_criteria: Formatted evaluation criteria (optional)
            idea: The research idea as the user wrote it; sets the language to write in
            
        Returns:
            str: Generated content
        """
        llm = self._get_llm(model_name, temperature)
        
        if word_limit is not None:
            prompt_template += f"\n\nIMPORTANT: Limit your response to approximately {word_limit} words."
        
        prompt_value = ChatPromptTemplate.from_template(prompt_template).invoke({
            # Repeat the required citations next to the context they come from
            "context": "REQUIRED CITATIONS: " + required_citations + "\n\n" + context,
            "question": query,
            "required_citations": required_citations,
            "user_instruction": user_instruction,
            "evaluation_criteria": evaluation_criteria or "",
            "literature": literature,
            "research_questions": research_questions,
            "study_plan": study_plan,
            "web_results": web_results
        })
        
        # Generate response
        response = llm.invoke([writing_rules(idea or query), *prompt_value.to_messages()])
        return response.content
    
    def _check_citations(
        self,
        answer: str, 
        required_base_citations: List[str],
        relevant_chunks: List[Document],
        model_name: str, 
        temperature: float,
        word_limit: Optional[int] = None
    ) -> str:
        """
        Check if all required base citations are included and fix if needed.
        Works with base citation IDs that are already normalized.
        
        Args:
            answer: Generated answer
            required_base_citations: List of base citation IDs that must be included
            relevant_chunks: List of relevant document chunks
            model_name: Name of the language model to use
            temperature: Temperature for generation
            word_limit: Optional word limit for the output
            
        Returns:
            str: The answer, revised if citations were missing
        """
        # Extract used citations
        included_citations = set(re.findall(r'\[CITATION: ([^\]]+)\]', answer))
        
        # Find missing citations
        missing_citations = set(required_base_citations) - included_citations
        
        # If no citations are missing, return the answer as is
        if not missing_citations:
            print("✅ All required base citations included in the answer")
            return answer
        
        print(f"⚠️ Missing base citations detected: {missing_citations}")
        
        # Get the LLM
        llm = self._get_llm(model_name, temperature)
        
        # Create fix prompt with explicit instructions
        fix_prompt = ChatPromptTemplate.from_template(
            f"""Your previous answer is missing citations from some important sources.
            
            Previous answer:
            {{answer}}
            
            Missing citations: {{missing_citations}}
            
            Context with these sources:
            {{missing_context}}
            
            Please revise your answer to include ONLY relevant information from the missing sources with proper citations.
            Integrate this information naturally into your existing answer. Maintain the overall coherence and flow. 
            Please deliver the response in plain text without any Markdown or formatting. Provide the output as raw text.
            
            IMPORTANT:
            1. Do not simply append information at the end - weave it throughout your answer where relevant.
            2. You MUST use EXACTLY this citation format: [CITATION: base_citation_id] - for example [CITATION: Smith2020TheoryArti]
            3. Use a separate citation bracket for each source - DO NOT combine multiple citations in one bracket.
                Correct: [CITATION: Smith2020TheoryArti], [CITATION: Jones2021Analysis]
                Incorrect: [CITATION: Smith2020TheoryArti; CITATION: Jones2021Analysis]
            4. DO NOT use numeric citations like [1], [2], etc. 
            5. DO NOT use author-date style citations (e.g., "Smith et al. (2020)").
            6. DO NOT use citations from the retreival context that are not in the missing citations.
            7. DO NOT use markdown.
            8. You may incorporate information from web results if provided, but DO NOT cite web sources.
            9. Keep the language of the previous answer.
            {"10. Ensure the output does not exceed the " + str(word_limit) + " words." if word_limit else ""}
            
            Revised answer:
            """
        )
        
        # Extract missing context - using base_citation_id which is already in the metadata
        missing_context = ""
        for chunk in relevant_chunks:
            base_citation_id = chunk.metadata.get('base_citation_id', '')
            if base_citation_id in missing_citations:
                missing_context += f"{chunk.page_content}\n[CITATION: {base_citation_id}]\n"
        
        # Format missing citations for prompt
        formatted_missing = ", ".join([f"[CITATION: {cid}]" for cid in missing_citations])
        
        # Generate improved answer
        prompt_value = fix_prompt.invoke({
            "answer": answer,
            "missing_citations": formatted_missing,
            "missing_context": missing_context
        })
        
        response = llm.invoke(prompt_value)
        revised_answer = response.content
        
        # Check if any numeric citations exist
        if re.search(r'\[\d+\]', revised_answer):
            print("⚠️ Numeric citations detected. Converting to citation_id format...")
            # Replace any remaining numeric citations with a warning
            revised_answer = re.sub(r'\[(\d+)\]', r'[CITATION NEEDED]', revised_answer)
        
        # Verify again
        included_citations = set(re.findall(r'\[CITATION: ([^\]]+)\]', revised_answer))
        still_missing = set(required_base_citations) - included_citations
        
        if still_missing:
            print(f"⚠️ Still missing base citations after revision: {still_missing}")
        else:
            print("✅ All base citations now included after revision")
            
        return revised_answer

    def generate_improved_research_idea(
        self,
        query: str,
        evaluation_criteria: List[Dict],
        current_research_idea: str = "",
        model_name: str = CHAT_MODEL,
        temperature: float = 0.7
    ) -> str:
        """
        Generate an improved research idea based on evaluation feedback.
        
        Args:
            query: Original research query
            evaluation_criteria: List of evaluation criteria with scores and justifications
            current_research_idea: The current research idea to improve upon
            model_name: Name of the language model to use
            temperature: Temperature parameter for generation
            
        Returns:
            str: Improved research idea
        """
        llm = self._get_llm(model_name, temperature)
        
        # Format the evaluation criteria
        criteria_text = self._format_evaluation_criteria(evaluation_criteria)
        
        # Create the prompt
        prompt = ChatPromptTemplate.from_template(
            """Your task is to revise the following research idea.
            
            Original research area: {query}
            
            Current research idea: {current_research_idea}
            
            Evaluation feedback: {criteria_text}
            
            Based on this feedback, please generate a new and simple one-line research idea. 
            
            IMPORTANT: 
            1. The idea should be like single research title without any punctuation.
            2. Do not include any citations or references.
            
            New research idea:"""
        )
        
        # Generate improved idea
        chain = prompt | llm | StrOutputParser()
        new_idea = chain.invoke({
            "query": query, 
            "current_research_idea": current_research_idea,
            "criteria_text": criteria_text
        })
        
        return new_idea.strip()
    
    
    def _gather_sources(self, query, user_instruction, specific_file_ids, top_k, model_name, temperature, use_web_search,
                        search_instruction=None, find_papers=None):
        """
        Collect everything the sections are written from. Returns the arguments _write_section needs.
        search_instruction and find_papers are for the search agent: what the search should
        address besides the idea, and how to look for new papers online.
        """
        with ThreadPoolExecutor(2) as pool:
            passages = pool.submit(
                find_passages, self.vector_store, query, search_instruction or user_instruction, top_k, find_papers
            )
            web_search = pool.submit(perform_web_search, query) if use_web_search else None
            rewritten_query = self._rewrite_query(query, model_name, temperature, user_instruction)
            web_results = None
            if web_search:
                web_results = web_search.result() or "No relevant web search results found."
            relevant_chunks = passages.result()
        
        context, references, required, chunks, url_mapping = retrieve_and_prepare_citations_with_ids(
            self.vector_store, 
            rewritten_query,
            specific_file_ids=specific_file_ids,
            relevant_chunks=relevant_chunks
        )
        return {
            "query": rewritten_query,
            "idea": query,
            "context": context,
            "references": references,
            "required": required,
            "chunks": chunks,
            "web_results": web_results
        }, url_mapping
    
    def _write_section(
        self, section, revising, sources, word_limit, model_name, temperature,
        user_instruction=None, evaluation_criteria=None, **other_sections
    ) -> str:
        """Write or revise one proposal section and make sure it cites the required papers."""
        log_rag_operation(f"✍️ Generating {section.replace('_', ' ')}...")
        text = self._generate_with_context(
            prompt_template=RESEARCH_PROMPTS[f"{section}_{'revision' if revising else 'initial'}"],
            query=sources["query"],
            idea=sources["idea"],
            context=sources["context"],
            required_citations=", ".join(f"[CITATION: {cid}]" for cid in sources["required"]) or "none",
            user_instruction=user_instruction,
            evaluation_criteria=evaluation_criteria,
            word_limit=word_limit,
            model_name=model_name,
            temperature=temperature,
            web_results=sources["web_results"],
            **other_sections
        )
        return self._check_citations(
            answer=text,
            required_base_citations=sources["required"],
            relevant_chunks=sources["chunks"],
            model_name=model_name,
            temperature=temperature,
            word_limit=word_limit
        )
    
    def run_research_pipeline(
        self,
        query: str,
        model_name: str = CHAT_MODEL,
        temperature: float = 0.0,
        top_k: int = 10,
        word_limit: Optional[Dict[str, int]] = None,
        use_web_search: bool = False,
        specific_file_ids: Optional[List[str]] = None,
        evaluation_criteria: Optional[List[Dict]] = None, 
        current_research: Optional[Dict[str, str]] = None,
        find_papers=None
    ) -> Dict[str, str]:
        """
        Write a full proposal from a single retrieval, or revise one if current_research is given.
        
        Args:
            query: Research area or topic to investigate
            model_name: Model name to use
            temperature: Generation temperature
            top_k: Number of chunks to retrieve
            word_limit: Word limit for each section (optional)
            use_web_search: Whether to use web search
            specific_file_ids: Papers that must be included
            evaluation_criteria: Criteria with the improvements to make (revision only)
            current_research: The proposal to revise
            find_papers: Function the search agent uses to find new papers online (see SearchAgent)
            
        Returns:
            Dict[str, str]: Text of each section, plus "url_mapping"
        """
        word_limit = word_limit or {}
        log_rag_operation(f"📝 Starting research pipeline for query: '{query}'")
        sources, url_mapping = self._gather_sources(
            query, None, specific_file_ids, top_k, model_name, temperature, use_web_search,
            search_instruction=self._format_evaluation_criteria(evaluation_criteria) if evaluation_criteria else None,
            find_papers=find_papers
        )
        
        revising = current_research is not None
        if revising:
            # Every section is revised against the previous proposal
            inputs = {
                "literature": current_research.get('literature', ''),
                "research_questions": current_research.get('research_goals', ''),
                "study_plan": current_research.get('study_plan', ''),
                "evaluation_criteria": self._format_evaluation_criteria(evaluation_criteria) if evaluation_criteria else ""
            }
        else:
            inputs = {}
        
        results = {"url_mapping": url_mapping}
        for section, variable in SECTIONS.items():
            text = self._write_section(
                section, revising, sources, word_limit.get(section), model_name, temperature, **inputs
            )
            if not revising:
                # A new proposal builds each section on the ones before it
                inputs[variable] = text
            results[section] = process_citation_with_ids(text, sources["references"])
        
        return results

    def generate_single_research_output(
        self,
        query: str,
        prompt_type: PromptType,
        model_name: str = CHAT_MODEL,
        temperature: float = 0.0,
        top_k: int = 3,
        user_instruction: Optional[str] = None,
        literature: str = "",
        research_questions: str = "",
        study_plan: str = "",
        word_limit: Optional[int] = None,
        use_web_search: bool = False,
        specific_file_ids: Optional[List[str]] = None
    ):
        """
        Write one proposal section, given the current text of all three.
        
        Returns:
            Tuple[str, Dict[str, str]]: Section text with references, and citation ID -> URL
        """
        sources, url_mapping = self._gather_sources(
            query, user_instruction, specific_file_ids, top_k, model_name, temperature, use_web_search
        )
        text = self._write_section(
            prompt_type, True, sources, word_limit, model_name, temperature,
            user_instruction=user_instruction,
            literature=literature,
            research_questions=research_questions,
            study_plan=study_plan
        )
        return process_citation_with_ids(text, sources["references"]), url_mapping

class SimpleResearchRAG:
    """
    A minimal RAG system without citation checks.
    """
    
    def __init__(
        self,
        vector_store_dir: str = "vector_store"
    ):
        """
        Initialize the SimpleResearchRAG system using a pre-built vector store.
        
        Args:
            vector_store_dir: Directory containing the persisted vector store
        """
        # Load the pre-built vector store
        self.vector_store = load_vector_store(
            vector_store_dir=vector_store_dir
        )
        
        if self.vector_store is None:
            raise ValueError(f"Could not load vector store from {vector_store_dir}")
    
    def _retrieve_context(self, query: str, top_k: int = 10) -> str:
        """Return the text of the top_k chunks best matching the query."""
        docs = self.vector_store.search(query, k=top_k)
        return "\n\n".join(f"Document {i+1}:\n{doc.page_content}" for i, doc in enumerate(docs))

    def generate_research_ideas(
        self,
        topics,
        num_ideas=3,
        model_name=CHAT_MODEL,
        temperature=0.5,
        top_k=5,
        use_web_search=False
    ):
        """
        Generate RAG-enhanced research ideas that combine multiple topics.
        
        Args:
            topics (list or str): List of topics or string to generate ideas for
            num_ideas (int): Number of ideas to generate
            model_name (str): Name of the model to use
            temperature (float): Creativity parameter (0.0-1.0)
            top_k (int): Number of chunks to retrieve
            use_web_search (bool): Whether to use web search for additional context
            
        Returns:
            list: A list of generated research ideas
        """
        # Combine topics into a single string
        combined_topic = ", ".join(topics) if isinstance(topics, list) else topics
        
        log_rag_operation("🔄 Gathering content from prior work to spur new ideas")    
        # Retrieve relevant context from vector store
        context = self._retrieve_context(
            query=combined_topic,
            top_k=top_k
        )
            
        web_results = None
        if use_web_search:
            web_results = perform_web_search(combined_topic)
            if web_results:
                context += f"\n\nWeb Search Results:\n{web_results}"
            
        # Get the prompt template
        prompt = get_rag_research_ideas_prompt()
            
        # Initialize the LLM
        llm = make_llm(model=model_name, temperature=temperature)
            
        # Create the chain
        chain = prompt | llm | StrOutputParser()
            
        # Generate ideas
        ideas = chain.invoke({
            "topic": combined_topic, 
            "num_ideas": num_ideas, 
            "context": context,
            "web_results": web_results
        })
            
        # One idea per line; drop any numbering or bullets
        ideas_list = [re.sub(r'^(?:\d+[.):\-]\s*|[-*•]\s+)', '', line.strip()) for line in ideas.splitlines()]
        ideas_list = [idea for idea in ideas_list if idea]
            
        print(f"Generated {len(ideas_list)} ideas with RAG: {ideas_list}")
        log_rag_operation(f"Generated {len(ideas_list)} ideas with RAG")
        return ideas_list, combined_topic

    def evaluate_research(
        self,
        research_data,
        criteria,
        model_name=EVAL_MODEL,
        temperature=0.7,
        top_k=8,
        use_web_search=False
    ):
        """
        Evaluate a research proposal with RAG-enhanced context.
        
        Args:
            research_data (dict): Dictionary containing research components
            criteria (list): List of evaluation criteria
            model_name (str): Name of the model to use
            temperature (float): Creativity parameter (0.0-1.0)
            top_k (int): Number of chunks to retrieve
            use_web_search (bool): Whether to use web search for additional context
            
        Returns:
            dict: Evaluation results in JSON format
        """

        # Extract research components
        research_idea = research_data.get('researchIdea', '')
        literature_synthesis = research_data.get('literatureSynthesis', '')
        research_goals = research_data.get('researchGoals', '')
        study_plan = research_data.get('studyPlan', '')
            
        # Format criteria list for the prompt
        criteria_text = ""
        for criterion in criteria:
            criterion_id = criterion.get('id')
            criterion_name = criterion.get('name', '')
            criterion_description = criterion.get('description', '')
            
            # Include the ID in the criteria text so the LLM knows to use it
            criteria_text += f"ID: {criterion_id} - {criterion_name}: {criterion_description}\n\n"
            
        # Combine all research components for context retrieval
        research_text = f"{research_idea} {literature_synthesis} {research_goals} {study_plan}"
        
        log_rag_operation("🔄 Start evaluating current research proposal")    
        # Retrieve relevant context
        context = self._retrieve_context(
            query=research_text,
            top_k=top_k
        )
            
        # Optionally add web search results
        if use_web_search:
            web_results = perform_web_search(research_idea)
            if web_results:
                context += f"\n\nWeb Search Results:\n{web_results}"
            
        # Get the evaluation prompt
        prompt_template = get_rag_research_evaluation_prompt()
            
        model = make_llm(
            model=model_name,
            temperature=temperature,
            max_tokens=4000
        )
            
        chat_prompt = ChatPromptTemplate.from_messages([
            ("system", "You are an expert in evaluating research and are known for your critical judgment, high standard, and constructive feedback on research ideas. You set a high bar for originality, rigor, and relevance. Your responses must be in valid JSON format."),
            ("user", prompt_template)
        ])
            
        # Set up JSON parser
        parser = JsonOutputParser()
            
        # Create the chain
        chain = chat_prompt | model | parser
        
        log_rag_operation("🔄 Start formulating evaluation results")       
        # Run the chain
        evaluation_results = chain.invoke({
            "research_idea": research_idea,
            "literature_synthesis": literature_synthesis,
            "research_goals": research_goals,
            "study_plan": study_plan,
            "criteria_text": criteria_text,
            "context": context
        })
            
        return evaluation_results

    def generate_more_reflections(
        self,
        research_data,
        criterion,
        existing_reflections,
        model_name=EVAL_MODEL,
        temperature=0.5,
        top_k=6,
        use_web_search=False
    ):
        """
        Generate additional reflections for a specific criterion with RAG-enhanced context.
        
        Args:
            research_data (dict): Dictionary containing research components
            criterion (dict): The specific criterion to generate reflections for
            existing_reflections (list): List of existing reflections to avoid duplication
            model_name (str): Name of the model to use
            temperature (float): Creativity parameter (0.0-1.0)
            top_k (int): Number of chunks to retrieve
            use_web_search (bool): Whether to use web search for additional context
            
        Returns:
            list: New reflections
        """
        try:
            # Extract research components
            research_idea = research_data.get('researchIdea', '')
            literature_synthesis = research_data.get('literatureSynthesis', '')
            research_goals = research_data.get('researchGoals', '')
            study_plan = research_data.get('studyPlan', '')
            
            # Format existing reflections for the prompt
            existing_reflections_text = ""
            for reflection in existing_reflections:
                existing_reflections_text += f"- {reflection}\n"
                
            # Create a more targeted query for this specific criterion
            criterion_name = criterion.get('name', '')
            criterion_description = criterion.get('description', '')
            query = f"{research_idea} {criterion_name} {criterion_description}"
            
            log_rag_operation("🔄 Start formulating more evaluation results")    
            # Retrieve relevant context
            context = self._retrieve_context(
                query=query,
                top_k=top_k
            )
            
            # Optionally add web search results
            if use_web_search:
                web_results = perform_web_search(f"{research_idea} {criterion_name} research")
                if web_results:
                    context += f"\n\nWeb Search Results:\n{web_results}"
            
            # Get the reflection prompt
            prompt_template = get_rag_more_reflections_prompt()
            
            model = make_llm(
                model=model_name,
                temperature=temperature,
                max_tokens=2000
            )
            
            chat_prompt = ChatPromptTemplate.from_messages([
                ("system", "You are an expert in evaluating research and are known for your critical judgment, high standard, and constructive feedback on research ideas. Your responses must be in valid JSON format."),
                ("user", prompt_template)
            ])
            
            # Set up JSON parser
            parser = JsonOutputParser()
            
            # Create the chain
            chain = chat_prompt | model | parser
            
            # Run the chain
            result = chain.invoke({
                "research_idea": research_idea,
                "literature_synthesis": literature_synthesis,
                "research_goals": research_goals,
                "study_plan": study_plan,
                "criterion_name": criterion_name,
                "criterion_description": criterion_description,
                "existing_reflections_text": existing_reflections_text,
                "context": context
            })
            
            # Extract reflections from result
            new_reflections = result.get('reflections', [])
            
            return new_reflections
            
        except Exception as e:
            import traceback
            error_traceback = traceback.format_exc()
            print(f"Error generating additional reflections: {e}")
            print(f"Traceback: {error_traceback}")
            
            # Return empty list on error
            return []