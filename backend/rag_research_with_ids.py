import os
from typing import Literal, Optional, Dict, Tuple, List
import re
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate, PromptTemplate
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser, CommaSeparatedListOutputParser
from utils.logging import log_rag_operation

# Import necessary functions from the cleaned RAG module
from utils.rag_basic import (
    load_vector_store,
    retrieve_and_prepare_citations_with_ids,
    process_citation_with_ids,
    perform_web_search
)

# Import research prompts
from utils.updatedPrompts import (
    get_research_prompt,
    get_rag_research_evaluation_prompt,
    get_rag_research_ideas_prompt,
    get_rag_more_reflections_prompt
)

# Define prompt types
PromptType = Literal["literature_exploration", "research_goals", "study_plan"]

class ImprovedResearchRAGSystem:
    """
    A class to manage Research RAG operations using a single retrieval operation
    for all research components. Updated to use citation_id based citations.
    """
    
    def __init__(
        self,
        vector_store_dir: str = "vector_store",
        embedding_model: str = "text-embedding-3-large"
    ):
        """
        Initialize the ImprovedResearchRAGSystem using a pre-built vector store.
        
        Args:
            vector_store_dir: Directory containing the persisted vector store
            embedding_model: Model name for embeddings
        """
        # Load the pre-built vector store
        self.vector_store = load_vector_store(
            vector_store_dir=vector_store_dir,
            embedding_model=embedding_model
        )
        
        if self.vector_store is None:
            raise ValueError(f"Could not load vector store from {vector_store_dir}")
        
        # Initialize LLM instances cache
        self._llm_cache: Dict[str, ChatOpenAI] = {}
    
    def _get_llm(self, model_name: str, temperature: float) -> ChatOpenAI:
        """
        Get or create an LLM instance with the specified parameters.
        
        Args:
            model_name: Name of the language model to use
            temperature: Temperature for generation
            
        Returns:
            ChatOpenAI: An LLM instance
        """
        # Create a key for the cache based on the parameters
        cache_key = f"{model_name}_{temperature}"
        
        # If we don't have this LLM configuration cached, create and cache it
        if cache_key not in self._llm_cache:
            print(f"🔄 Creating new LLM instance with model={model_name}, temp={temperature}")
            log_rag_operation(f"🔄 Creating new LLM instance with model={model_name}, temp={temperature}")
            self._llm_cache[cache_key] = ChatOpenAI(
                model_name=model_name,
                temperature=temperature
            )
        else:
            print(f"✓ Using cached LLM instance: {cache_key}")
            log_rag_operation(f"✓ Using cached LLM instance: {cache_key}")
            
        return self._llm_cache[cache_key]
    
    def _rewrite_query(self, query: str, model_name: str, temperature: float, user_instruction: Optional[str]) -> str:
        """
        Rewrite the query to improve retrieval quality.
        
        Args:
            query: Original query
            model_name: Name of the language model to use
            temperature: Temperature for generation
            user_instruction: Optional user-provided instruction to refine the query
            
        Returns:
            str: A single rewritten query optimized for academic search
        """
        llm = self._get_llm(model_name, temperature)
        
        # Rewrite prompt
        rewrite_prompt = ChatPromptTemplate.from_template(
            """Generate ONE specific and improved search query to retrieve relevant academic information based on the user's original query.
            
            User Instruction: {user_instruction_section}
            
            Original Query: {query}
            
            Your task is to create a single, well-structured academic search query that will yield high-quality, relevant results.
            
            Generate only the search query (no explanation needed):
            """
        )
        
        rewriter = rewrite_prompt | llm | StrOutputParser()
        rewritten_query = rewriter.invoke({"query": query, "user_instruction_section": user_instruction or "No additional instructions provided."})
        
        # Clean up any unwanted formatting that might be returned
        rewritten_query = rewritten_query.strip()
        
        print(f"✏️ Rewritten query: '{rewritten_query}'")
        log_rag_operation(f"✏️ Rewritten query: '{rewritten_query}'")
        
        return rewritten_query
    
    def _generate_targeted_search_query(
        self,
        query: str,
        evaluation_criteria: List[Dict],
        model_name: str = "gpt-4o-mini",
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
        
        print(f"🎯 Generating targeted search query based on improvements...")
        log_rag_operation(f"🎯 Generating targeted search query based on improvements...")
        
        search_expansion_prompt = ChatPromptTemplate.from_template(
            """You are helping to find academic papers that would improve a research proposal.

            Original Research Topic: {query}

            Identified Areas for Improvement:
            {improvements_text}

            Generate ONE specific search query to find academic papers that would help address these improvements. 
            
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
        
        criteria_text = "SELECTED IMPROVEMENTS TO INCORPORATE:\n"
        for criterion in evaluation_criteria:
            criteria_name = criterion.get('name', 'Unnamed criterion')
                
             # Only add criterion name if it has improvements
            if 'improvements' in criterion and criterion.get('improvements'):
                criteria_text += f"- {criteria_name}:\n"
                    
                # Add selected improvements
                for improvement in criterion.get('improvements'):
                    criteria_text += f"  * {improvement}\n"
                    
                criteria_text += "\n"  # Add extra line between criteria
            
            # If no improvements were found in any criteria
            if criteria_text == "SELECTED IMPROVEMENTS TO INCORPORATE:\n":
                criteria_text += "  No specific improvements selected. Provide a general refinement of the research proposal.\n"
        
        return criteria_text
    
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
        model_name: str = "gpt-3.5-turbo",
        temperature: float = 0.0,
        web_results: Optional[str] = None,
        evaluation_criteria: Optional[List[Dict]] = None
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
            previous_content: Previous version of content (optional)
            
        Returns:
            str: Generated content
        """
        llm = self._get_llm(model_name, temperature)
        
        # Add word limit if specified
        word_limit_text = ""
        if word_limit:
            word_limit_text = f"\n\nIMPORTANT: Limit your response to approximately {word_limit} words."
        
        # Create prompt value based on available inputs
        prompt_inputs = {
            "context": context,
            "question": query,
            "required_citations": required_citations,
            "user_instruction": user_instruction,
            "evaluation_criteria": evaluation_criteria if evaluation_criteria is not None else ""
        }
        
        # Emphasize required citations by adding a prefix to the context
        highlighted_citations = "REQUIRED CITATIONS: " + required_citations + "\n\n"
        # Modify the context to highlight required citations
        prompt_inputs["context"] = highlighted_citations + context
        
        if literature is not None:
            prompt_inputs["literature"] = literature
            
        if research_questions is not None:
            prompt_inputs["research_questions"] = research_questions

        if study_plan is not None:
            prompt_inputs["study_plan"] = study_plan
            
        if web_results is not None:
            prompt_inputs["web_results"] = web_results
            
        if evaluation_criteria is not None:
            prompt_inputs["evaluation_criteria"] = evaluation_criteria
        
        # Add word limit to the template if specified
        if word_limit is not None:
            prompt_template += word_limit_text
        
        # Create prompt from template
        prompt = ChatPromptTemplate.from_template(prompt_template)
        prompt_value = prompt.invoke(prompt_inputs)
        
        # print("\n" + "="*50)
        # print("PROMPT SENT TO MODEL:")
        # print("="*50)
        
        # # For ChatPromptTemplate, the content is in the messages
        # if hasattr(prompt_value, "messages"):
        #     for message in prompt_value.messages:
        #         print(f"Role: {message.type}")
        #         print(f"Content: {message.content}")
        #         print("-"*50)
        # else:
        #     # Fallback if it's not a ChatPromptTemplate
        #     print(prompt_value)
        
        # print("="*50 + "\n")
        
        # Generate response
        response = llm.invoke(prompt_value)
        return response.content
    
    def _check_citations(
        self,
        answer: str, 
        required_base_citations: List[str],
        relevant_chunks: List[Document],
        base_citation_ids: Dict[str, str],
        model_name: str, 
        temperature: float,
        word_limit: Optional[int] = None
    ) -> Tuple[str, Dict[str, str]]:
        """
        Check if all required base citations are included and fix if needed.
        Works with base citation IDs that are already normalized.
        
        Args:
            answer: Generated answer
            required_base_citations: List of base citation IDs that must be included
            relevant_chunks: List of relevant document chunks
            base_citation_ids: Dictionary mapping base citation IDs to references
            model_name: Name of the language model to use
            temperature: Temperature for generation
            word_limit: Optional word limit for the output
            
        Returns:
            Tuple[str, Dict[str, str]]: Revised answer and base citation IDs dictionary
        """
        # Extract used citations
        included_citations = set(re.findall(r'\[CITATION: ([^\]]+)\]', answer))
        
        # Find missing citations
        missing_citations = set(required_base_citations) - included_citations
        
        # If no citations are missing, return the answer as is
        if not missing_citations:
            print("✅ All required base citations included in the answer")
            return answer, base_citation_ids
        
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
            {"9. Ensure the output does not exceed the " + str(word_limit) + " words." if word_limit else ""}
            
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
            
        return revised_answer, base_citation_ids

    def generate_improved_research_idea(
        self,
        query: str,
        evaluation_criteria: List[Dict],
        current_research_idea: str = "",
        model_name: str = "gpt-3.5-turbo",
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
            """You are an expert research ideation assistant. Your goal is to improve an existing research idea based on evaluation feedback.
            
            Original research area: {query}
            
            Current research idea: {current_research_idea}
            
            {criteria_text}
            
            Based on this feedback, generate a new, precise, and one-line research idea. 
            The new idea should be innovative and address the evaluation criteria.
            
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
    
    
    def run_research_pipeline(
        self,
        query: str,
        model_name: str = "gpt-3.5-turbo",
        temperature: float = 0.0,
        top_k: int = 10,
        word_limit: Optional[Dict[str, int]] = None,
        use_web_search: bool = False,
        specific_file_ids: Optional[str] = None,
        specific_file_metadata: Optional[Dict[str, str]] = None,
        evaluation_criteria: Optional[List[Dict]] = None, 
        current_research: Optional[Dict[str, str]] = None,
        generate_new_idea: bool = False
    ) -> Dict[str, str]:
        """
        Run the complete research pipeline with a single retrieval operation.
        Uses base citation IDs from the beginning.
        
        Args:
            query: Research area or topic to investigate
            model_name: Model name to use
            temperature: Generation temperature
            top_k: Number of chunks to retrieve
            word_limit: Dictionary mapping prompt types to word limits (optional)
            use_web_search: Whether to use web search
            specific_file_id: Identifier of a specific file to include
            specific_file_metadata: Dictionary of metadata key-value pairs to filter
            
        Returns:
            Dict[str, str]: Dictionary mapping prompt types to research outputs
        """
        # Initialize result dictionary
        results = {}
        
        # Initialize word limits dictionary if not provided
        if word_limit is None:
            word_limit = {}
        
        # Mark whether it is revision    
        is_revision = current_research is not None
            
        # Generate improved research idea if requested
        if generate_new_idea and evaluation_criteria:
            print(f"🔄 Generating improved research idea based on evaluation...")
            log_rag_operation(f"🔄 Generating improved research idea based on evaluation...")
            
            current_idea = ""
            if current_research and "research_idea" in current_research:
                current_idea = current_research["research_idea"]
            
            improved_idea = self.generate_improved_research_idea(
                query=query,
                evaluation_criteria=evaluation_criteria,
                current_research_idea=current_idea,
                model_name=model_name,
                temperature=temperature + 0.2
            )
            
            # Update the query with the improved idea
            query = improved_idea
            print(f"✅ Generated improved research idea: '{improved_idea}'")
            
            # Store the new idea in results
            results["new_research_idea"] = improved_idea

        # Prepare evaluation criteria text for prompts if provided
        evaluation_criteria_text = ""
        if evaluation_criteria:
            evaluation_criteria_text = self._format_evaluation_criteria(evaluation_criteria)
            # print(f"📖 Evaluation content:", evaluation_criteria_text)    
        
        print(f"📝 Starting research pipeline for query: '{query}'")
        log_rag_operation(f"📝 Starting research pipeline for query: '{query}'")
        
        # Step 1: Rewrite query for better retrieval
        rewritten_query = self._rewrite_query(query, model_name, temperature, user_instruction=None)
        
        # Step 2: Retrieve relevant chunks (done only once)
        print(f"🔍 Retrieving relevant chunks for all research components...")
        log_rag_operation(f"🔍 Retrieving relevant chunks for all research components...")
        
        context, base_citation_ids, required_base_citations, relevant_chunks, url_mapping = retrieve_and_prepare_citations_with_ids(
            self.vector_store, 
            rewritten_query,
            specific_file_ids=specific_file_ids,
            specific_file_metadata=specific_file_metadata,
            top_k=top_k
        )
        
        # Format the required citations as a list for the prompt
        formatted_required_citations = ", ".join([f"[CITATION: {cid}]" for cid in required_base_citations])
        
        # Step 2.5: Perform web search if enabled
        web_results = None
        if use_web_search:
            web_results = perform_web_search(query)
            if web_results:
                print("✅ Web search completed successfully")
            else:
                print("⚠️ Web search returned no results or failed")
                web_results = "No relevant web search results found."
        
        # Extract previous versions if in revision mode
        previous_literature = current_research.get('literature', '') if is_revision else None
        previous_research_goals = current_research.get('research_goals', '') if is_revision else None
        previous_study_plan = current_research.get('study_plan', '') if is_revision else None
        
        # Step 3: Generate literature synthesis
        print(f"📚 Generating literature synthesis...")
        log_rag_operation(f"📚 Generating literature synthesis...")
        
        if is_revision:
            literature_template = get_research_prompt('literature_exploration_revision').template
        
            literature = self._generate_with_context(
                prompt_template=literature_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=previous_literature,
                research_questions=previous_research_goals,
                study_plan=previous_study_plan,
                word_limit=word_limit.get("literature_exploration"),
                model_name=model_name,
                temperature=temperature,
                web_results=web_results,
                evaluation_criteria=evaluation_criteria_text
            )
        
        else:
            literature_template = get_research_prompt('literature_exploration_initial').template
        
            literature = self._generate_with_context(
                prompt_template=literature_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                word_limit=word_limit.get("literature_exploration"),
                model_name=model_name,
                temperature=temperature,
                web_results=web_results
            )
        
        # Check citations for literature synthesis
        literature, updated_base_citation_ids = self._check_citations(
            answer=literature,
            required_base_citations=required_base_citations,
            relevant_chunks=relevant_chunks,
            base_citation_ids=base_citation_ids,
            model_name=model_name,
            temperature=temperature,
            word_limit=word_limit.get("literature_exploration")
        )
        
        # Process citations for literature synthesis
        literature_with_refs = process_citation_with_ids(literature, updated_base_citation_ids)
        results["literature_exploration"] = literature_with_refs
        
        # Step 4: Generate research goals and problem statements
        print(f"🎯 Generating research goals and problem statements...")
        log_rag_operation(f"🎯 Generating research goals and problem statements...")
        
        if is_revision:
            research_goals_template = get_research_prompt("research_goals_revision").template
            
            research_goals = self._generate_with_context(
                prompt_template=research_goals_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=previous_literature,
                research_questions=previous_research_goals,
                study_plan=previous_study_plan,
                word_limit=word_limit.get("research_goals"),
                model_name=model_name,
                temperature=temperature,
                web_results=web_results,
                evaluation_criteria=evaluation_criteria_text
            )
        else:
            research_goals_template = get_research_prompt("research_goals_initial").template
            
            research_goals = self._generate_with_context(
                prompt_template=research_goals_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=literature,
                word_limit=word_limit.get("research_goals"),
                model_name=model_name,
                temperature=temperature,
                web_results=web_results
            )
        
        # Check citations for research goals
        research_goals, _ = self._check_citations(
            answer=research_goals,
            required_base_citations=required_base_citations,
            relevant_chunks=relevant_chunks,
            base_citation_ids=updated_base_citation_ids,  # Use the updated base citation IDs
            model_name=model_name,
            temperature=temperature,
            word_limit=word_limit.get("research_goals")
        )
        
        research_goals_with_refs = process_citation_with_ids(research_goals, updated_base_citation_ids)
        results["research_goals"] = research_goals_with_refs
        
        # Step 5: Generate study plan
        print(f"📋 Generating study plan...")
        log_rag_operation(f"📋 Generating study plan...")
        
        if is_revision:
            study_plan_template = get_research_prompt("study_plan_revision").template
            
            study_plan = self._generate_with_context(
                prompt_template=study_plan_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=previous_literature,
                research_questions=previous_research_goals,
                study_plan=previous_study_plan,
                word_limit=word_limit.get("study_plan"),
                model_name=model_name,
                temperature=temperature,
                web_results=web_results,
                evaluation_criteria=evaluation_criteria_text
            )
        else:
            study_plan_template = get_research_prompt("study_plan_initial").template
            
            study_plan = self._generate_with_context(
                prompt_template=study_plan_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=literature,
                research_questions=research_goals,
                word_limit=word_limit.get("study_plan"),
                model_name=model_name,
                temperature=temperature,
                web_results=web_results
            )           
        
        # Check citations for study plan
        study_plan, _ = self._check_citations(
            answer=study_plan,
            required_base_citations=required_base_citations,
            relevant_chunks=relevant_chunks,
            base_citation_ids=updated_base_citation_ids,  # Use the updated base citation IDs
            model_name=model_name,
            temperature=temperature,
            word_limit=word_limit.get("study_plan")
        )

        study_plan_with_refs = process_citation_with_ids(study_plan, updated_base_citation_ids)
        results["study_plan"] = study_plan_with_refs
        
        # Add the URL mapping to results
        results['url_mapping'] = url_mapping
        
        # Step 6: Return all results
        return results

    def generate_single_research_output(
        self,
        query: str,
        prompt_type: PromptType,
        model_name: str = "gpt-3.5-turbo",
        temperature: float = 0.0,
        top_k: int = 3,
        user_instruction: Optional[str] = None,
        literature: Optional[str] = None,
        research_questions: Optional[str] = None,
        study_plan: Optional[str] = None,
        word_limit: Optional[int] = None,
        use_web_search: bool = False,
        specific_file_ids: Optional[List[str]] = None,
        specific_file_metadata: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Generate a single research output with the specified prompt type.
        Uses base citation IDs from the beginning.
        
        Args:
            query: Research area or topic to investigate
            prompt_type: Type of research prompt to use
            model_name: Model name to use
            temperature: Generation temperature
            top_k: Number of chunks to retrieve
            user_instruction: User instruction for the model (optional)
            literature: Literature synthesis for research goals and study plan (optional)
            research_questions: Research questions for study plan (optional)
            word_limit: Soft limit by including a word count instruction (optional)
            
        Returns:
            str: Research output with references
        """
        # Create a word limit dictionary if needed
        word_limit_dict = {prompt_type: word_limit} if word_limit is not None else None
        
        # Perform web search if enabled
        web_results=None
        
        if use_web_search:
            web_results = perform_web_search(query)
            if web_results:
                print("✅ Web search completed successfully")
            else:
                print("⚠️ Web search returned no results or failed")
                web_results = "No relevant web search results found."
                
        # Initialize url_mapping to collect URLs
        url_mapping = {}
        
        # If we need to generate just one component and have the prerequisites
        if prompt_type == "research_goals" and literature is not None:
            # Rewrite query
            rewritten_query = self._rewrite_query(query, model_name, temperature, user_instruction)
            
            print(f"🔍 Retrieving relevant chunks for research goals component...")
            log_rag_operation(f"🔍 Retrieving relevant research goals component...")
            # Retrieve relevant chunks
            context, base_citation_ids, required_base_citations, relevant_chunks, chunk_url_mapping = retrieve_and_prepare_citations_with_ids(
                self.vector_store, 
                rewritten_query, 
                specific_file_ids=specific_file_ids,
                specific_file_metadata=specific_file_metadata,
                top_k=top_k
            )
            
            # Update url_mapping with retrieved URLs
            url_mapping.update(chunk_url_mapping)
            
            # Format the required citations
            formatted_required_citations = ", ".join([f"[CITATION: {cid}]" for cid in required_base_citations])
            
            print(f"🎯 Generating research goals and problem statements...")
            log_rag_operation(f"🎯 Generating research goals and problem statements...")
            # Generate research goals
            research_goals_template = get_research_prompt('research_goals_revision').template
            
            research_goals = self._generate_with_context(
                prompt_template=research_goals_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                user_instruction=user_instruction,
                literature=literature,
                research_questions=research_questions,
                study_plan=study_plan,
                word_limit=word_limit,
                model_name=model_name,
                temperature=temperature,
                web_results=web_results
            )
            
            # Check citations
            research_goals, updated_base_citation_ids = self._check_citations(
                answer=research_goals,
                required_base_citations=required_base_citations,
                relevant_chunks=relevant_chunks,
                base_citation_ids=base_citation_ids,
                model_name=model_name,
                temperature=temperature,
                word_limit=word_limit
            )
            
            # Process citations
            formatted_output = process_citation_with_ids(research_goals, updated_base_citation_ids)
            
            # Return both the formatted output and URL mapping
            return formatted_output, url_mapping
            
        elif prompt_type == "study_plan" and literature is not None and research_questions is not None:
            # Rewrite query
            rewritten_query = self._rewrite_query(query, model_name, temperature, user_instruction)
            
            print(f"🔍 Retrieving relevant chunks for study plan component...")
            log_rag_operation(f"🔍 Retrieving relevant chunks for study plan component...")
            
            # Retrieve relevant chunks
            context, base_citation_ids, required_base_citations, relevant_chunks, chunk_url_mapping = retrieve_and_prepare_citations_with_ids(
                self.vector_store, 
                rewritten_query, 
                specific_file_ids=specific_file_ids,
                specific_file_metadata=specific_file_metadata,
                top_k=top_k
            )
            
            # Update url_mapping with retrieved URLs
            url_mapping.update(chunk_url_mapping)
            
            # Format the required citations
            formatted_required_citations = ", ".join([f"[CITATION: {cid}]" for cid in required_base_citations])
            
            print(f"📋 Generating study plan...")
            log_rag_operation(f"📋 Generating study plan...")
            # Generate study plan
            study_plan_template = get_research_prompt("study_plan_revision").template
            
            study_plan = self._generate_with_context(
                prompt_template=study_plan_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=literature,
                research_questions=research_questions,
                study_plan=study_plan,
                user_instruction=user_instruction,
                word_limit=word_limit,
                model_name=model_name,
                temperature=temperature,
                web_results=web_results
            )
            
            # Check citations
            study_plan, updated_base_citation_ids = self._check_citations(
                answer=study_plan,
                required_base_citations=required_base_citations,
                relevant_chunks=relevant_chunks,
                base_citation_ids=base_citation_ids,
                model_name=model_name,
                temperature=temperature,
                word_limit=word_limit
            )
            
            # Process citations
            formatted_output = process_citation_with_ids(study_plan, updated_base_citation_ids)
            
            # Return both the formatted output and URL mapping
            return formatted_output, url_mapping
        
        elif prompt_type == "literature_exploration":
            # Rewrite query
            rewritten_query = self._rewrite_query(query, model_name, temperature, user_instruction)
            
            print(f"🔍 Retrieving relevant chunks for literature_exploration...")
            log_rag_operation(f"🔍 Retrieving relevant chunks for literature_exploration...")
            # Retrieve relevant chunks
            context, base_citation_ids, required_base_citations, relevant_chunks, chunk_url_mapping = retrieve_and_prepare_citations_with_ids(
                self.vector_store, 
                rewritten_query, 
                specific_file_ids=specific_file_ids,
                specific_file_metadata=specific_file_metadata,
                top_k=top_k
            )
            
            # Update url_mapping with retrieved URLs
            url_mapping.update(chunk_url_mapping)
            
            # Format the required citations
            formatted_required_citations = ", ".join([f"[CITATION: {cid}]" for cid in required_base_citations])
            
            # Generate literature synthesis
            literature_template = get_research_prompt("literature_exploration_revision").template
            print(f"📚 Generating literature synthesis...")
            log_rag_operation(f"📚 Generating literature synthesis...")
            
            literature = self._generate_with_context(
                prompt_template=literature_template,
                query=query,
                context=context,
                required_citations=formatted_required_citations,
                literature=literature,
                research_questions=research_questions,
                study_plan=study_plan,
                user_instruction=user_instruction,
                word_limit=word_limit,
                model_name=model_name,
                temperature=temperature,
                web_results=web_results
            )
            
            # Check citations
            literature, updated_base_citation_ids = self._check_citations(
                answer=literature,
                required_base_citations=required_base_citations,
                relevant_chunks=relevant_chunks,
                base_citation_ids=base_citation_ids,
                model_name=model_name,
                temperature=temperature,
                word_limit=word_limit
            )
            
            # Process citations
            formatted_output = process_citation_with_ids(literature, updated_base_citation_ids)
            
            # Return both the formatted output and URL mapping
            return formatted_output, url_mapping
            
        # Otherwise, run the full pipeline and return the requested component
        results = self.run_research_pipeline(
            query=query,
            model_name=model_name,
            temperature=temperature,
            top_k=top_k,
            word_limit=word_limit_dict,
            use_web_search=use_web_search,
            specific_file_metadata=specific_file_metadata,
        )
        
        return results.get(prompt_type, "Error: Research component not generated."), results.get("url_mapping", {})

class SimpleResearchRAG:
    """
    A minimal RAG system without citation checks.
    """
    
    def __init__(
        self,
        vector_store_dir: str = "vector_store",
        embedding_model: str = "text-embedding-3-large"
    ):
        """
        Initialize the SimpleResearchRAG system using a pre-built vector store.
        
        Args:
            vector_store_dir: Directory containing the persisted vector store
            embedding_model: Model name for embeddings
        """
        # Load the pre-built vector store
        self.vector_store = load_vector_store(
            vector_store_dir=vector_store_dir,
            embedding_model=embedding_model
        )
        
        if self.vector_store is None:
            raise ValueError(f"Could not load vector store from {vector_store_dir}")
    
    def _retrieve_context(
        self, 
        query: str, 
        top_k: int = 10,
        specific_file_ids: Optional[str] = None,
        specific_file_metadata: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Retrieve relevant context for the query.
        
        Args:
            query: Research query
            top_k: Number of chunks to retrieve
            specific_file_ids: Identifier of a specific file to include
            specific_file_metadata: Dictionary of metadata key-value pairs to filter
            
        Returns:
            str: Retrieved context as a string
        """
        # Create the retriever
        retriever = self.vector_store.as_retriever(search_kwargs={"k": top_k})
        
        # Add filter for specific file if provided
        filter_dict = {}
        if specific_file_ids:
            filter_dict["source"] = specific_file_ids
        
        # Add additional metadata filters if provided
        if specific_file_metadata:
            filter_dict.update(specific_file_metadata)
            
        # Apply filters if any
        if filter_dict:
            retriever.search_kwargs["filter"] = filter_dict
        
        # Retrieve documents
        docs = retriever.invoke(query)
        
        # Format documents as a single string
        context = "\n\n".join([f"Document {i+1}:\n{doc.page_content}" for i, doc in enumerate(docs)])
        
        return context

    def generate_research_ideas(
        self,
        topics,
        num_ideas=3,
        model_name="gpt-4o-mini",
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
        
        log_rag_operation(f"🔄 Gathering content from prior work to spur new ideas")    
        # Retrieve relevant context from vector store
        context = self._retrieve_context(
            query=combined_topic,
            top_k=top_k,
            specific_file_ids=None,
            specific_file_metadata=None
        )
            
        # Optionally add web search results
        if use_web_search:
            web_results = perform_web_search(combined_topic)
            if web_results:
                context += f"\n\nWeb Search Results:\n{web_results}"
        
        print("web_results for user topics:", web_results)    
        # Initialize the output parser
        output_parser = CommaSeparatedListOutputParser()
            
        # Get the prompt template
        prompt = get_rag_research_ideas_prompt()
            
        # Initialize the LLM
        llm = ChatOpenAI(model=model_name, temperature=temperature)
            
        # Create the chain
        chain = prompt | llm | output_parser
            
        # Generate ideas
        ideas = chain.invoke({
            "topic": combined_topic, 
            "num_ideas": num_ideas, 
            "context": context,
            "web_results": web_results,
            "format_instructions": output_parser.get_format_instructions()
        })
            
        # Process the ideas to remove any numbering
        ideas_list = []
        if isinstance(ideas, list):
            for idea in ideas:
                # Convert to string and strip whitespace
                idea_text = str(idea).strip()
                # Remove numbering patterns like "1." or "1)" or "1 -" at the beginning
                idea_text = re.sub(r'^\d+[\.\)\-:]?\s*', '', idea_text)
                ideas_list.append(idea_text)
            
        print(f"Generated {len(ideas_list)} ideas with RAG: {ideas_list}")
        log_rag_operation(f"Generated {len(ideas_list)} ideas with RAG")
        return ideas_list, combined_topic

    def evaluate_research(
        self,
        research_data,
        criteria,
        model_name="claude-3-5-sonnet-20240620",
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
        
        log_rag_operation(f"🔄 Start evaluating current research proposal")    
        # Retrieve relevant context
        context = self._retrieve_context(
            query=research_text,
            top_k=top_k,
            specific_file_ids=None,
            specific_file_metadata=None
        )
            
        # Optionally add web search results
        if use_web_search:
            web_results = perform_web_search(research_idea)
            if web_results:
                context += f"\n\nWeb Search Results:\n{web_results}"
            
        # Get the evaluation prompt
        prompt_template = get_rag_research_evaluation_prompt()
            
        # Use Claude for evaluation and get API key from environment variable
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
                
        model = ChatAnthropic(
            model=model_name,
            anthropic_api_key=api_key,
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
        
        log_rag_operation(f"🔄 Start formulating evaluation results")       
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
        model_name="claude-3-5-sonnet-20240620",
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
            
            log_rag_operation(f"🔄 Start formulating more evaluation results")    
            # Retrieve relevant context
            context = self._retrieve_context(
                query=query,
                top_k=top_k,
                specific_file_ids=None,
                specific_file_metadata=None
            )
            
            # Optionally add web search results
            if use_web_search:
                from utils.rag_basic import perform_web_search
                web_results = perform_web_search(f"{research_idea} {criterion_name} research")
                if web_results:
                    context += f"\n\nWeb Search Results:\n{web_results}"
            
            # Get the reflection prompt
            prompt_template = get_rag_more_reflections_prompt()
            
            # Get API key from environment variable
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if not api_key:
                raise ValueError("ANTHROPIC_API_KEY environment variable not set")
                
            model = ChatAnthropic(
                model=model_name,
                anthropic_api_key=api_key,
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