import React, { useState, useEffect, useRef } from 'react';
import {
  Typography,
  Box,
  Stack,
  Alert,
  CircularProgress
} from '@mui/joy';
import SynthesisEditor from './SynthesisEditor';
import CompareButton from './CompareButton';

// const API_URL = 'http://localhost:5000';
const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';

const ResearchGoals = ({
  onUpdateUrlMapping = null,
  selectedQuestions = [],
  onToggleQuestion,
  onSync,
  synthesis = '',
  formattedSynthesis = '',
  references = '',
  formattedReferences = '',
  citationMap = {},
  isProcessing = false,
  onSaveContent,
  confirmedResearchIdea = '', // Research topic to use
  onUpdateReferences = null, // Function to update references in parent
  literatureSynthesis = '', // Literature synthesis to send to the API
  allowContentEditing = true,
  allowLLMInstructions = true,
  allowTextRevise = true,
  showCompareButton = false,
  onCompare = null,
  onCreateSnapshot = null
}) => {
  // State variables for synthesis editing
  const [localSynthesis, setLocalSynthesis] = useState(synthesis);
  const [editableSynthesis, setEditableSynthesis] = useState('');
  const [isEditing, setIsEditing] = useState(false);
  const [synthesizing, setSynthesizing] = useState(false);
  const [error, setError] = useState(null);
  const [processingStatus, setProcessingStatus] = useState(null);
  const [isSaveInitiated, setIsSaveInitiated] = useState(false);

  // State variables for API updates
  const [isApiUpdate, setIsApiUpdate] = useState(false);
  const prevStateRef = useRef({
    synthesis,
    isProcessing,
    synthesizing
  });

  // Clean up the research goals text
  const cleanedSynthesis = React.useMemo(() => {
    if (!synthesis) return '';
    
    // First, check if text starts with "Research Goals:" or similar variations
    let cleaned = synthesis;
    
    // Try different regex patterns to match potential headers
    const headerPatterns = [
      /^\*\*Research Goals and Problem Statements:\*\*\s*/i,
      /^\*\*Research Goals:\*\*\s*/i,
      /^Research Goals and Problem Statements:\s*/i,
      /^Research Goals:\s*/i,
      /^\# Research Goals\s*/i
    ];
    
    for (const pattern of headerPatterns) {
      if (pattern.test(cleaned)) {
        cleaned = cleaned.replace(pattern, '');
        break;
      }
    }
    
    // No need to remove references section as they're now managed centrally
    
    return cleaned.trim();
  }, [synthesis]);

  // Update local synthesis when the prop changes
  useEffect(() => {
    const prevState = prevStateRef.current;
    
    // Detect API updates: content changed during/after processing/synthesizing
    if (synthesis !== prevState.synthesis && !isSaveInitiated) {
      console.log("Detected API update for research goals:", {
        prevSynthesis: prevState.synthesis?.length,
        newSynthesis: synthesis?.length
      });
      
      // Flag as API update
      setIsApiUpdate(true);
      
      // Update editable synthesis
      setLocalSynthesis(cleanedSynthesis);
      setEditableSynthesis(cleanedSynthesis);
      
    } else {
      // For regular updates, just update the reference
      setIsApiUpdate(false);
    }
    
    // Update reference
    prevStateRef.current = {
      synthesis,
      isProcessing,
      synthesizing
    };
  }, [synthesis, isProcessing, synthesizing, cleanedSynthesis]);

  const handleReviseResearchGoals = React.useCallback(async (instruction) => {
    if (!instruction.trim()) {
      alert('Please provide an instruction for the revision.');
      return;
    }

    if (onCreateSnapshot) {
      onCreateSnapshot();
    }
    
    setIsApiUpdate(true);
    setSynthesizing(true);
    setProcessingStatus('Revising research goals...');
    setError(null);
    
    try {
      // Use the confirmed research idea if available
      const synthesisQuery = confirmedResearchIdea;

      const enhancedQuery = `
        Primary research topic: ${synthesisQuery}
        Specific query expansion instructions: ${instruction}
      `;
      
      const response = await fetch(`${API_URL}/api/questions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: enhancedQuery,
          instruction: instruction,
          specific_file_ids: [], // Optional: could add if needed
          literature: literatureSynthesis,
          research_goals: localSynthesis
        }),
      });
      
      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Failed to revise research goals');
      }
      
      // Get the updated content
      const newResearchGoals = data['research questions'] || '';
      
      const urlMapping = data.url_mapping || {};
      
      // Check for references section
      const hasReferencesSection = /References:[\s\S]*$/i.test(newResearchGoals);
      
      if (hasReferencesSection) {
        // Extract and separate content and references
        const cleanedGoals = newResearchGoals.replace(/References:[\s\S]*$/i, '').trim();
        const extractedRefs = newResearchGoals.match(/References:[\s\S]*$/i)[0].trim();
        
        setIsApiUpdate(true);
        setLocalSynthesis(cleanedGoals);
        setEditableSynthesis(cleanedGoals);
        
        // Update parent's references if a handler was provided
        if (onUpdateReferences && extractedRefs) {
          onUpdateReferences(extractedRefs);
        }

        if (onUpdateUrlMapping && Object.keys(urlMapping).length > 0) {
          onUpdateUrlMapping(urlMapping);
        }

        if (onSaveContent) {
          onSaveContent(cleanedGoals);
        }

      } else {
        // No references section - just update content
        setIsApiUpdate(true);
        setLocalSynthesis(newResearchGoals);
        setEditableSynthesis(newResearchGoals);

        if (onUpdateUrlMapping && Object.keys(urlMapping).length > 0) {
          onUpdateUrlMapping(urlMapping);
        }

        // Update parent content if onSaveContent is provided
        if (onSaveContent) {
          onSaveContent(newResearchGoals);
        }
      }
      
      setProcessingStatus('Research goals updated successfully!');
      
    } catch (err) {
      console.error('Error revising research goals:', err);
      setError(err.message || 'An error occurred while revising research goals');
    } finally {
      setSynthesizing(false);
      setTimeout(() => {
        setIsApiUpdate(false);
      }, 500);
    }
  }, [confirmedResearchIdea, literatureSynthesis, onUpdateReferences, onUpdateUrlMapping, onSaveContent]);

  // Handler for saving edited synthesis
  const handleSaveSynthesis = (editedContent) => {
    setIsSaveInitiated(true);
    console.log("Saving edited research goals:", editedContent);
    
    // Update the local state with the edited content
    setLocalSynthesis(editedContent);
    setEditableSynthesis(editedContent);  // Ensure consistency for continued editing
    
    // Update the parent component's state
    if (onSaveContent) {
      onSaveContent(editedContent);
    }
    
    // Clear API update flag after user edit and save
    setIsApiUpdate(false);
    
    // Optionally show a success message
    setProcessingStatus('Changes saved successfully!');
    setTimeout(() => setProcessingStatus(null), 2000);
    setTimeout(() => {
      setIsSaveInitiated(false);
    }, 100);
  };

  // Function to get content to display based on state
  const getContentToDisplay = () => {

    if (isProcessing || synthesizing) {
      if (isApiUpdate && synthesis) {
        return synthesis;
      }
      
      if (editableSynthesis || localSynthesis || cleanedSynthesis) {
        return editableSynthesis || localSynthesis || cleanedSynthesis;
      }
      
      return '';
    }
    
    // Otherwise, show the editable content
    return editableSynthesis || localSynthesis || cleanedSynthesis || '';
  };

  return (
    <Box sx={{ mb: 3 }}>
      <Box sx={{ 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'space-between', 
        mb: 2 
      }}>
        <Typography level="title-md">
          2. Research goals
        </Typography>
        {/* <CompareButton
          visible={showCompareButton}
          onClick={onCompare}
          section="goals"
          disabled={isProcessing || synthesizing}
        /> */}
      </Box>

      {/* Show error if there is one */}
      {error && (
        <Alert color="danger" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {/* {synthesizing && (
        <Box sx={{ display: 'flex', alignItems: 'center', my: 2 }}>
          <CircularProgress size="sm" />
          <Typography level="body-sm" sx={{ ml: 2 }}>
            Generating research questions...
          </Typography>
        </Box>
      )} */}
      
      {/* Show processing status message if there is one */}
      {processingStatus && !isProcessing && !synthesizing && (
        <Alert color="primary" sx={{ mb: 2 }}>
          {processingStatus}
        </Alert>
      )}
      
      {/* Use the SynthesisEditor component with the centralized citation system */}
      <SynthesisEditor
        synthesis={getContentToDisplay()}
        formattedSynthesis={formattedSynthesis}
        isEditing={isEditing}
        setIsEditing={setIsEditing}
        editableSynthesis={editableSynthesis}
        setEditableSynthesis={setEditableSynthesis}
        onSave={handleSaveSynthesis}
        onRevise={handleReviseResearchGoals}
        onSync={onSync}
        processing={isProcessing}
        synthesizing={synthesizing}
        references={references}
        formattedReferences={formattedReferences}
        citationMap={citationMap}
        isApiUpdate={isApiUpdate}
        allowContentEditing={allowContentEditing}
        allowLLMInstructions={allowLLMInstructions}
        allowTextRevise={allowTextRevise} 
        onCreateSnapshot={onCreateSnapshot}
        sectionType="goals" 
        researchIdea={confirmedResearchIdea} 
        compareButton={
          showCompareButton ? (
            <CompareButton
              visible={true}
              onClick={onCompare}
              section="goals"
              disabled={isProcessing}
            />
          ) : null
        }
      />
      
      <Stack direction="row" spacing={1} sx={{ mt: 2 }}>
        <Box sx={{ flexGrow: 1 }} />
      </Stack>
    </Box>
  );
};

export default ResearchGoals;