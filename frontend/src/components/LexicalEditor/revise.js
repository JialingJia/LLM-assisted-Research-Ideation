const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';

/**
 * Call the API to revise text based on user instruction
 * 
 * @param {string} selectedText - The text selected by the user (empty if cursor-only)
 * @param {string} instruction - The user's instruction for revision
 * @param {boolean} isCursorOnly - Whether this is an insertion at cursor position
 * @param {string} sectionType - The type of section (literature, goals, plan)
 * @param {string} researchIdea - The overall research topic
 * @param {string} sectionContent - The current content of the section
 * @param {number} cursorPosition - Position of the cursor if in insert mode
 * @returns {Promise<Object>} - The API response with revised text
 */
export async function reviseText(
  selectedText, 
  instruction, 
  isCursorOnly, 
  sectionType, 
  researchIdea, 
  sectionContent, 
  cursorPosition = 0
) {
  try {
    console.log('Calling revise API with:', {
      selectedText: selectedText?.substring(0, 50) + '...',
      instruction,
      isCursorOnly,
      sectionType,
      researchIdea: researchIdea?.substring(0, 50) + '...',
      contentLength: sectionContent?.length,
      cursorPosition
    });

    const response = await fetch(`${API_URL}/api/revise_text`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        selected_text: selectedText,
        instruction: instruction,
        is_cursor_only: isCursorOnly,
        section_type: sectionType,
        research_idea: researchIdea,
        section_content: sectionContent,
        cursor_position: cursorPosition
      }),
    });
    
    // Log the raw response details
    console.log('API Response Status:', response.status, response.statusText);
    console.log('Response Headers:', [...response.headers.entries()]);
    
    // Get the text content first
    const responseText = await response.text();
    console.log('Raw API Response:', responseText);
    
    // Then try to parse it as JSON if it looks like JSON
    let data;
    try {
      data = JSON.parse(responseText);
    } catch (parseError) {
      console.error('Failed to parse response as JSON:', parseError);
      return {
        success: false,
        message: `API returned invalid JSON: ${responseText.substring(0, 100)}...`,
        revised_text: ''
      };
    }
    
    if (!response.ok) {
      throw new Error(data.message || 'Failed to revise text');
    }
    
    return data;
  } catch (error) {
    console.error('Error revising text:', error);
    throw error;
  }
}

// You can add more functions related to revision here if needed

export default {
  reviseText
};