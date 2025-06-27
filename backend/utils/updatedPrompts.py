from typing import Dict
from langchain.prompts import PromptTemplate

# Centralized citation format instructions
CITATION_PROMPT = """
CITATION FORMAT INSTRUCTIONS:
1. You MUST cite sources using ONLY this format: [CITATION: base_citation_id]
   Example: [CITATION: Smith2020TheoryArti]
2. Use a separate citation bracket for each source - DO NOT combine multiple citations in one bracket.
   Correct: [CITATION: Smith2020TheoryArti], [CITATION: Jones2021Analysis]
   Incorrect: [CITATION: Smith2020TheoryArti; CITATION: Jones2021Analysis]
3. DO NOT use numeric citations like [1], [2], etc.
4. DO NOT use author-date style citations (e.g., "Smith et al. (2020)").
5. DO NOT use citations from the retrieval context that are not in the missing citations.
6. CRITICAL: Only use citation IDs that appear in the context. DO NOT invent citations.
7. You may incorporate information from web results if provided, but DO NOT cite web sources.
8. You MUST include information from ALL the following sources: {required_citations}
"""

# 1.0. Literature Exploration & Synthesis Prompt
LITERATURE_EXPLORATION_PROMPT_INITIAL = f"""
Based ONLY on the provided academic context, synthesize the current state of knowledge related to the research idea and articulate how it informs or motivates the idea.

Context:
{{context}}

Research Idea: 
{{question}}

Web Results (Optional):
{{web_results}}

INSTRUCTIONS: 
1. Analyze information from the provided academic context and only synthesize relevant content.
2. Rationalize the research idea based on the gap identified from the literature.
3. Finally describe how the proposed research idea helps to address these gaps.

{CITATION_PROMPT}

Literature Synthesis:
"""

# 1.1. Literature Exploration & Synthesis Prompt
LITERATURE_EXPLORATION_PROMPT_REVISION = f"""
You are revising an existing literature synthesis. Please carefully revise the existing literature synthesis based on suggested revisions or user instructions and do not use markdown formatting.

Previous Version of Literature Synthesis:
{{literature}}

Research Goals and Problem Statements:
{{research_questions}}

Study Plan:
{{study_plan}}

Suggested Revisions:
{{evaluation_criteria}}

User Instruction:
{{user_instruction}}

New Academic Context:
{{context}}

Web Results (Optional):
{{web_results}}

REVISION GUIDELINES:
1. PRIORITY ORDER - Address changes in this order:
   a. First, address user instruction and suggested revisions (if provided) based on new academic context or web results
   b. Second, incorporate your new content into the previous literature instead of rewriting from scratch
   c. Third, try maintain previous content and citations.

2. SELECTIVE APPROACH:
   a. Analyze the previous version paragraph by paragraph
   b. KEEP sections that are already well-written and accurate
   c. MODIFY ONLY the sections that need improvement

3. COHERENCE:
   a. Ensure smooth transitions between unchanged and revised sections
   b. Maintain logical flow throughout the document
   c. Verify all citations in the previous literature version are maintained

{CITATION_PROMPT}

Literature Synthesis:
"""

# 2.0. Research Goals & Problem Statements Prompt
RESEARCH_GOALS_PROMPT_INITIAL = f"""
Based ONLY on the provided academic context, generate the research goal and corresponding research questions based on the current research idea with a summary text. Do not use markdown formatting.

Context:
{{context}}

Research Idea: 
{{question}}

Literature:
{{literature}}

INSTRUCTIONS: 
1. First, articulate the research goal of this study, such as this study aims to...
2. Second, generate corresponding research questions based on the goals with a short descriptive summary.
3. Consider both theoretical contributions and practical applications.
4. ONLY formulate 2-3 specific research questions that address gaps in the literature.

{CITATION_PROMPT}

Research Goals and Problem Statements:
"""

# 2.0. Research Goals & Problem Statements Prompt
RESEARCH_GOALS_PROMPT_REVISION = f"""
You are revising an existing research goal. Please carefully revise the previous research goal and corresponding research questions based on the suggested revisions and user instructions and do not use markdown formatting.

literature Synthesis: 
{{literature}}

Previous Version of Research Goals and Problem Statements:
{{research_questions}}

Study Plan:
{{study_plan}}

Suggested Revisions:
{{evaluation_criteria}}

User Instruction:
{{user_instruction}}

New Academic Context:
{{context}}

Web Results (Optional):
{{web_results}}

REVISION GUIDELINES:
1. PRIORITY ORDER - Address changes in this order:
   a. First, address user instruction and suggested revisions (if provided) based on new academic context or web results
   b. Second, incorporate your new solution into the previous research goal instead of rewriting from scratch
   c. Third, try maintain previous citations and content.

2. SELECTIVE APPROACH:
   a. Analyze the previous version paragraph by paragraph
   b. KEEP sections that are already well-written and accurate
   c. MODIFY ONLY the sections that need improvement

3. COHERENCE:
   a. Ensure smooth transitions between unchanged and revised sections
   b. Maintain logical flow throughout the document
   c. Verify all citations in the previous research goal version are maintained

{CITATION_PROMPT}

Research Goals and Problem Statements:
"""

# 3.0. Study Plan Development Prompt
STUDY_PLAN_PROMPT_INITIAL = f"""
Based on the provided academic context AND the research questions, develop a comprehensive study plan to address these specific research goals. Do not use markdown formatting.

Context:
{{context}}

Research Idea: 
{{question}}

Literature:
{{literature}}

Research Questions:
{{research_questions}}

INSTRUCTIONS: 
1. Use ONLY information from the provided context to design an appropriate research plan.
2. Clearly describe each step for the plan
3. Don't repeat Literature and Research Questions.

{CITATION_PROMPT}

Study Plan:
"""

# 3.0. Study Plan Development Prompt
STUDY_PLAN_PROMPT_REVISION = f"""
You are revising an existing study plan. Please carefully revise the previous the study plan based on the suggested revisions or user instructions and do not use markdown formatting.

literature Synthesis: 
{{literature}}

Research Goals and Problem Statements:
{{research_questions}}

Previous Version of Study Plan:
{{study_plan}}

Suggested Revision:
{{evaluation_criteria}}

User Instruction:
{{user_instruction}}

New Academic Context:
{{context}}

Web Results (Optional):
{{web_results}}

REVISION GUIDELINES:
1. PRIORITY ORDER - Address changes in this order:
   a. First, address user instruction and suggested revisions (if provided) based on new academic context or web results
   b. Second, incorporate your new solution into the previous study plan instead of rewriting from scratch
   c. Third, try maintain previous citations and content.

2. SELECTIVE APPROACH:
   a. Analyze the previous version paragraph by paragraph
   b. KEEP sections that are already well-written and accurate
   c. MODIFY ONLY the sections that need improvement

3. COHERENCE:
   a. Ensure smooth transitions between unchanged and revised sections
   b. Maintain logical flow throughout the document
   c. Verify all citations in the previous study plan version are maintained

{CITATION_PROMPT}

Study Plan:
"""

# 4. RAG-enhanced Research Idea Generation Prompt
RAG_RESEARCH_IDEAS_PROMPT = """
Brainstorm {num_ideas} novel, feasible, and impactful research directions based on user provided {topic}.

Brainstorming criteria:
Novel: The research idea presents a new and original contribution to the field.
Feasible: The research can be completed with available resources and within a reasonable timeframe.
Impactful: The research has potential to make a significant contribution to theory or practice.

Here is relevant academic context to inspire your ideas:
{context}

Web Results (Optional):
{web_results}

INSTRUCTIONS: 
1. Each idea should point to a different research direction.
2. Be creative and think about unexplored angles where these fields intersect.
3. Ground your ideas in the academic literature and criteria.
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
2. Reflection could include both strengths and limitations
3. Ground your evaluation in the retrieved academic context where possible
4. Do not include citations in your evaluation
5. Use the exact numeric ID value provided for each criterion, not its name

Return your evaluation as a JSON object with the following structure:
{{
    "evaluations": [
        {{
            "criteriaId": <NUMERIC_ID>,
            "reflections": ["Detailed reflection"],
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

# Retrieved Academic Context
{context}

Please provide 1-2 NEW critical reflections based on the new retrieved academic context that:
1. Are different from the existing reflections
2. Provide short and concise analysis of the research proposal based on the criterion
3. Explore different aspects or angles not covered in existing reflections
4. Include both strengths and limitations
5. IMPORTANT, do not specify document references in the new reflections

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

# Create PromptTemplates for initial research generation
def get_initial_literature_exploration_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for literature exploration and synthesis."""
    return PromptTemplate(
        template=LITERATURE_EXPLORATION_PROMPT_INITIAL,
        input_variables=["context", "question", "required_citations", "web_results"]
    )

def get_initial_research_goals_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for research goals and problem statements."""
    return PromptTemplate(
        template=RESEARCH_GOALS_PROMPT_INITIAL,
        input_variables=["context", "question", "literature", "required_citations"]
    )

def get_initial_study_plan_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for study plan development."""
    return PromptTemplate(
        template=STUDY_PLAN_PROMPT_INITIAL,
        input_variables=["context", "question", "literature", "research_questions", "required_citations"]
    )

# Create PromptTemplates for revised research generation
def get_revision_literature_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for revising literature synthesis."""
    return PromptTemplate(
        template=LITERATURE_EXPLORATION_PROMPT_REVISION,
        input_variables=[
            "context", 
            "question", 
            "required_citations", 
            "literature",
            "research_questions",
            "study_plan",
            "evaluation_criteria",
            "user_instruction",
            "web_results"
        ]
    )
    
def get_revision_research_goals_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for revising research goals."""
    return PromptTemplate(
        template=RESEARCH_GOALS_PROMPT_REVISION,
        input_variables=[
            "context", 
            "question", 
            "required_citations", 
            "literature",
            "research_questions",
            "study_plan",
            "evaluation_criteria",
            "user_instruction",
            "web_results"
        ]
    )
    
def get_revision_study_plan_prompt() -> PromptTemplate:
    """Returns a PromptTemplate for revising research goals."""
    return PromptTemplate(
        template=STUDY_PLAN_PROMPT_REVISION,
        input_variables=[
            "context", 
            "question", 
            "literature",
            "research_questions",
            "study_plan",
            "required_citations", 
            "evaluation_criteria",
            "user_instruction",
            "web_results"
        ]
    )

# Dictionary mapping prompt types to their respective PromptTemplate functions
RESEARCH_PROMPTS: Dict[str, callable] = {
    "literature_exploration_initial": get_initial_literature_exploration_prompt,
    "literature_exploration_revision": get_revision_literature_prompt,
    "research_goals_initial": get_initial_research_goals_prompt,
    "research_goals_revision": get_revision_research_goals_prompt,
    "study_plan_initial": get_initial_study_plan_prompt,
    "study_plan_revision": get_revision_study_plan_prompt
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
        input_variables=["topic", "num_ideas", "context", "web_results","format_instructions"]
    )

def get_rag_research_evaluation_prompt() -> str:
    """Returns the RAG-enhanced research evaluation prompt template string."""
    return RAG_RESEARCH_EVALUATION_PROMPT

def get_rag_more_reflections_prompt() -> str:
    """Returns the RAG-enhanced more reflections prompt template string."""
    return RAG_MORE_REFLECTIONS_PROMPT