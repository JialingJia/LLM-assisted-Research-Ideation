from typing import Dict
from langchain.prompts import PromptTemplate

# 1. Literature Exploration & Synthesis Prompt
LITERATURE_EXPLORATION_PROMPT = """
Based ONLY on the provided academic context, synthesize the current state of knowledge related to the research idea and articulate how it informs or motivates the idea.

Context:
{context}

Research Idea: {question}

Previous version: {previous_content}

Suggested improvement: {evaluation_criteria}

User Instruction: {user_instruction}

Web Results (Optional):
{web_results}

INSTRUCTIONS: 
1. Analyze and synthesize PRIMARILY the information from the provided academic context.
2. First, identify key themes, patterns, and trends across the literature.
3. Second, note any significant gaps.
4. Third, articulate how the proposed research idea helps to address these gaps.
5. If previous version and suggested improvement are provided, create an improved version.

CITATION FORMAT INSTRUCTIONS:
1. You MUST cite sources using ONLY this format: [CITATION: base_citation_id]
   Example: [CITATION: Smith2020TheoryArti]
2. Use a separate citation bracket for each source - DO NOT combine multiple citations in one bracket.
   Correct: [CITATION: Smith2020TheoryArti], [CITATION: Jones2021Analysis]
   Incorrect: [CITATION: Smith2020TheoryArti; CITATION: Jones2021Analysis]
3. DO NOT use numeric citations like [1], [2], etc.
4. DO NOT use author-date style citations (e.g., "Smith et al. (2020)").
5. DO NOT use citations from the retreival context that are not in the missing citations.
6. CRITICAL: Only use citation IDs that appear in the context. DO NOT invent citations.
7. You may incorporate information from web results if provided, but DO NOT cite web sources.
8. You MUST include information from ALL the following sources: {required_citations}

Literature Synthesis:
"""

# 2. Research Goals & Problem Statements Prompt
RESEARCH_GOALS_PROMPT = """
Based ONLY on the provided academic context, generate the research goal and corresponding research questions based on the current research idea with a summary text. Do not use markdown formatting.

Context:
{context}

Research Idea: {question}

Previous version: {previous_content}

Suggested improvement: {evaluation_criteria}

User Instruction: {user_instruction}

Literature:
{literature}

INSTRUCTIONS: 
1. First, articulate the research goal of this study, such as this study aims to...
2. Second, generate corresponding research questions based on the goals with a short descriptive summary.
3. Consider both theoretical contributions and practical applications.
4. ONLY formulate 2-3 specific research questions that address gaps in the literature.
5. If previous version and suggested improvement are provided, create an improved version.

CITATION FORMAT INSTRUCTIONS:
1. You MUST cite sources using ONLY this format: [CITATION: base_citation_id].
   Example: [CITATION: Smith2020TheoryArti]
2. Use a separate citation bracket for each source - DO NOT combine multiple citations in one bracket.
   Correct: [CITATION: Smith2020TheoryArti], [CITATION: Jones2021Analysis]
   Incorrect: [CITATION: Smith2020TheoryArti; CITATION: Jones2021Analysis]
3. DO NOT use numeric citations like [1], [2], etc.
4. DO NOT use author-date style citations (e.g., "Smith et al. (2020)").
5. DO NOT use citations from the retreival context that are not in the missing citations.
6. Only use citation IDs that appear in the context. DO NOT invent citations.
7. You MUST include information from ALL the following sources: {required_citations}

Research Goals and Problem Statements:
"""

# 3. Study Plan Development Prompt
STUDY_PLAN_PROMPT = """
Based on the provided academic context AND the research questions, develop a comprehensive study plan to address these specific research goals. Do not use markdown formatting.

Context:
{context}

Research Idea: {question}

Previous version: {previous_content}

Suggested improvement: {evaluation_criteria}

User Instruction: {user_instruction}

Literature:
{literature}

Research Questions:
{research_questions}

INSTRUCTIONS: 
1. Use ONLY information from the provided context to design an appropriate research approach.
2. Don't repeat Literature and Research Questions.
3. If previous version and suggested improvement are provided, create an improved version.

CITATION FORMAT INSTRUCTIONS:
1. You MUST cite sources using ONLY this format: [CITATION: base_citation_id]
   Example: [CITATION: Smith2020TheoryArti]
2. Use a separate citation bracket for each source - DO NOT combine multiple citations in one bracket.
   Correct: [CITATION: Smith2020TheoryArti], [CITATION: Jones2021Analysis]
   Incorrect: [CITATION: Smith2020TheoryArti; CITATION: Jones2021Analysis]
3. DO NOT use numeric citations like [1], [2], etc.
4. DO NOT use author-date style citations (e.g., "Smith et al. (2020)").
5. DO NOT use citations from the retreival context that are not in the missing citations.
6. You may incorporate information from web results if provided, but DO NOT cite web sources.
7. Only use citation IDs that appear in the context. DO NOT invent citations.
8. You MUST include information from ALL the following sources: {required_citations}

Study Plan:
"""

# 4. RAG-enhanced Research Idea Generation Prompt
RAG_RESEARCH_IDEAS_PROMPT = """
Generate {num_ideas} unique and innovative research directions based on the {topic}.

Here is relevant academic context to inspire your ideas:
{context}

INSTRUCTIONS: 
1. Each idea should point to a different research direction that leverages the academic context provided.
2. Be creative and think about unexplored angles where these fields intersect.
3. Ground your ideas in the academic literature while pushing boundaries.
4. Each idea should be a single sentence without any punctuation, starting with a capital letter.
5. Do not include citations in your ideas.

{format_instructions}
"""

# 5. RAG-enhanced Research Evaluation Prompt
RAG_RESEARCH_EVALUATION_PROMPT = """
Evaluate the following research proposal based on the provided criteria.
Use the retrieved academic context to inform your evaluation where relevant.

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

# Retrieved Academic Context (Use this to inform your evaluation)
{context}

For each criterion, provide one critical reflection:

Important instructions:
1. Provide a brief and concise analysis of the research proposal based on the criterion
2. Include both strengths and limitations
3. Ground your evaluation in the retrieved academic context where possible
4. Do not include citations in your evaluation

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
"""

# 6. RAG-enhanced More Reflections Prompt
RAG_MORE_REFLECTIONS_PROMPT = """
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

# Retrieved Academic Context (Use this to inform your evaluation)
{context}

Please provide 1-2 NEW critical reflections that:
1. Are different from the existing reflections
2. Provide short and concise analysis of the research proposal based on the criterion
3. Explore different aspects or angles not covered in existing reflections
4. Include both strengths and limitations
5. Do not include citations in your evaluation

Return your reflections as a JSON array:
{{
    "reflections": [
        "Detailed reflection 1",
        "Detailed reflection 2",
        "Detailed reflection 3"
    ]
}}

Only return valid JSON. Do not include any other text in your response.
"""

# Create PromptTemplates for each research component
def get_literature_exploration_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for literature exploration and synthesis."""
    return PromptTemplate(
        template=LITERATURE_EXPLORATION_PROMPT,
        input_variables=["context", "question", "required_citations", "web_results", "user_instruction", "previous_content", "evaluation_criteria"],
        # Make the potentially missing parameters optional with default values
        partial_variables={
            "previous_content": "",
            "evaluation_criteria": ""
        }
    )

def get_research_goals_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for research goals and problem statements."""
    return PromptTemplate(
        template=RESEARCH_GOALS_PROMPT,
        input_variables=["context", "question", "literature", "required_citations", "user_instruction", "previous_content", "evaluation_criteria"],
        # Make the potentially missing parameters optional with default values
        partial_variables={
            "previous_content": "",
            "evaluation_criteria": ""
        }
    )

def get_study_plan_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for study plan development."""
    return PromptTemplate(
        template=STUDY_PLAN_PROMPT,
        input_variables=["context", "question", "literature", "research_questions", "required_citations", "user_instruction", "previous_content", "evaluation_criteria"],
        # Make the potentially missing parameters optional with default values
        partial_variables={
            "previous_content": "",
            "evaluation_criteria": ""
        }
    )

# Dictionary mapping prompt types to their respective PromptTemplate functions
RESEARCH_PROMPTS: Dict[str, callable] = {
    "literature_exploration": get_literature_exploration_prompt,
    "research_goals": get_research_goals_prompt,
    "study_plan": get_study_plan_prompt
}

# Function to get a specific research prompt by type
def get_research_prompt(prompt_type: str) -> PromptTemplate:
    """
    Get a specific research prompt by type.
    
    Args:
        prompt_type: One of 'literature_exploration', 'research_goals', or 'study_plan'
        
    Returns:
        PromptTemplate: The requested prompt template
        
    Raises:
        ValueError: If an invalid prompt type is provided
    """
    if prompt_type not in RESEARCH_PROMPTS:
        valid_types = list(RESEARCH_PROMPTS.keys())
        raise ValueError(f"Invalid prompt type '{prompt_type}'. Must be one of: {valid_types}")
    
    return RESEARCH_PROMPTS[prompt_type]()

def get_rag_research_ideas_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for RAG-enhanced research idea generation."""
    return PromptTemplate(
        template=RAG_RESEARCH_IDEAS_PROMPT,
        input_variables=["topic", "num_ideas", "context", "format_instructions"]
    )

def get_rag_research_evaluation_prompt() -> str:
    """Returns the RAG-enhanced research evaluation prompt template string."""
    return RAG_RESEARCH_EVALUATION_PROMPT

def get_rag_more_reflections_prompt() -> str:
    """Returns the RAG-enhanced more reflections prompt template string."""
    return RAG_MORE_REFLECTIONS_PROMPT