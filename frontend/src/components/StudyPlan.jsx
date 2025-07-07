import React, { useState, useEffect, useRef } from 'react';
import {
  Typography,
  Box,
  Alert,
  CircularProgress
} from '@mui/joy';
import SynthesisEditor from './SynthesisEditor';
import CompareButton from './CompareButton';

// const API_URL = 'http://localhost:5000';
const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';

const StudyPlan = ({ 
  onUpdateUrlMapping = null,
  synthesis = '',
  formattedSynthesis = '', 
  references = '',
  formattedReferences = '', 
  citationMap = {}, 
  isProcessing = false,
  onSync,
  onSaveContent,
  literatureSynthesis = '', // Literature synthesis to send to the API
  researchGoals = '', // Research goals to send to the API
  confirmedResearchIdea = '', // Research topic to use
  onUpdateReferences = null, // Function to update references in parent
  allowContentEditing = true,
  allowLLMInstructions = true,
  allowTextRevise = true,
  showCompareButton = false,
  onCompare = null,
  onCreateSnapshot = null
}) => {
  // Simplified state management - focus on the content being edited
  const [localSynthesis, setLocalSynthesis] = useState(synthesis);
  const [editableSynthesis, setEditableSynthesis] = useState('');
  const [isEditing, setIsEditing] = useState(false);
  const [synthesizing, setSynthesizing] = useState(false);
  const [error, setError] = useState(null);
  const [processingStatus, setProcessingStatus] = useState(null);
  const [isSaveInitiated, setIsSaveInitiated] = useState(false);

  // Track API updates
  const [isApiUpdate, setIsApiUpdate] = useState(false);
  const prevSynthesisRef = useRef({
    synthesis,
    isProcessing,
    synthesizing
  });

  // Clean up the study plan text
  const cleanedSynthesis = React.useMemo(() => {
    if (!synthesis) return '';
    
    // First, check if text starts with "**Study Plan:**" or similar variations
    let cleaned = synthesis;
    
    // Try different regex patterns to match potential headers
    const headerPatterns = [
      /^\*\*Study Plan:\*\*\s*/i,
      /^Study Plan:\s*/i,
      /^\# Study Plan\s*/i,
      /^\*\*Study Plan\*\*:\s*/i
    ];
    
    for (const pattern of headerPatterns) {
      if (pattern.test(cleaned)) {
        cleaned = cleaned.replace(pattern, '');
        break;
      }
    }
    
    return cleaned.trim();
  }, [synthesis]);

  // Update local content when synthesis prop changes (e.g., from API)
  // useEffect(() => {
  //   // Check if this is an API update or initial load
  //   if (synthesis !== prevSynthesisRef.current) {
  //     console.log("Synthesis updated from props:", {
  //       prevSynthesis: prevSynthesisRef.current?.length,
  //       newSynthesis: synthesis?.length
  //     });
      
  //     // Flag as API update
  //     setIsApiUpdate(true);
      
  //     // Update both local states to ensure consistency
  //     setLocalSynthesis(cleanedSynthesis);
  //     setEditableSynthesis(cleanedSynthesis);
      
  //     // Update ref to track future changes
  //     prevSynthesisRef.current = synthesis;
  //   }
  // }, [synthesis, cleanedSynthesis]);

  useEffect(() => {
    const prevState = prevSynthesisRef.current;
    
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
    prevSynthesisRef.current = {
      synthesis,
      isProcessing,
      synthesizing
    };
  }, [synthesis, isProcessing, synthesizing, cleanedSynthesis]);

  // Handler for study plan revision using API
  const handleReviseStudyPlan = React.useCallback(async (instruction) => {
    if (!instruction.trim()) {
      alert('Please provide an instruction for the revision.');
      return;
    }

    if (onCreateSnapshot) {
      onCreateSnapshot();
    }
    
    setIsApiUpdate(true);
    setSynthesizing(true);
    setProcessingStatus('Revising study plan...');
    setError(null);
    
    try {
      // Use the confirmed research idea if available
      const synthesisQuery = confirmedResearchIdea;

      const enhancedQuery = `
        Primary research topic: ${synthesisQuery}
        Specific query expansion instructions: ${instruction}
      `;
      
      const response = await fetch(`${API_URL}/api/plan`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: enhancedQuery,
          instruction: instruction,
          specific_file_ids: [], // Optional: could add if needed
          literature: literatureSynthesis,
          research_goals: researchGoals,
          study_plan:localSynthesis
        }),
      });
      
      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Failed to revise study plan');
      }
      
      // Get the updated content
      const newStudyPlan = data['study plan'] || '';
      const urlMapping = data.url_mapping || {};
      
      // Check for references section
      const hasReferencesSection = /References:[\s\S]*$/i.test(newStudyPlan);
      
      if (hasReferencesSection) {
        // Extract and separate content and references
        const cleanedPlan = newStudyPlan.replace(/References:[\s\S]*$/i, '').trim();
        const extractedRefs = newStudyPlan.match(/References:[\s\S]*$/i)[0].trim();
        
        setIsApiUpdate(true);
        setLocalSynthesis(cleanedPlan);
        setEditableSynthesis(cleanedPlan);
        
        // Update parent's references if a handler was provided
        if (onUpdateReferences && extractedRefs) {
          onUpdateReferences(extractedRefs);
        }
        
        if (onUpdateUrlMapping && Object.keys(urlMapping).length > 0) {
          onUpdateUrlMapping(urlMapping);
        }

        if (onSaveContent) {
          onSaveContent(cleanedPlan);
        }

      } else {
        // No references section - just update content
        setIsApiUpdate(true);
        setLocalSynthesis(newStudyPlan);
        setEditableSynthesis(newStudyPlan);
        
        if (onUpdateUrlMapping && Object.keys(urlMapping).length > 0) {
          onUpdateUrlMapping(urlMapping);
        }
        // Update parent content if onSaveContent is provided
        if (onSaveContent) {
          onSaveContent(newStudyPlan);
        }
      }
      
      setProcessingStatus('Study plan updated successfully!');
      
    } catch (err) {
      console.error('Error revising study plan:', err);
      setError(err.message || 'An error occurred while revising study plan');
    } finally {
      setSynthesizing(false);
      setTimeout(() => {
        setIsApiUpdate(false);
      }, 500);
    }
  }, [confirmedResearchIdea, literatureSynthesis, researchGoals, onUpdateReferences,onUpdateUrlMapping, onSaveContent]);

  // Simplified handler for saving edited content
  const handleSaveSynthesis = (editedContent) => {
    setIsSaveInitiated(true)
    console.log("Saving edited study plan:", editedContent);
    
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
    setTimeout(() => setProcessingStatus(null), 2000);  // Clear message after 2 seconds
    setTimeout(() => {
      setIsSaveInitiated(false);
    }, 100);
  };

  // Get content to display based on state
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
          3. Study Plan
        </Typography>
        {/* <CompareButton
          visible={showCompareButton}
          onClick={onCompare}
          section="plan"
          disabled={isProcessing || synthesizing}
        /> */}
      </Box>
      
      {/* Show error if there is one */}
      {error && (
        <Alert color="danger" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      
      {/* Show processing status message if there is one */}
      {processingStatus && !isProcessing && !synthesizing && (
        <Alert color="primary" sx={{ mb: 2 }}>
          {processingStatus}
        </Alert>
      )}
      
      {/* Use the SynthesisEditor component with the simplified approach */}
      <SynthesisEditor
        synthesis={getContentToDisplay()}
        formattedSynthesis={formattedSynthesis}
        isEditing={isEditing}
        setIsEditing={setIsEditing}
        editableSynthesis={editableSynthesis}
        setEditableSynthesis={setEditableSynthesis}
        onSave={handleSaveSynthesis}
        onRevise={handleReviseStudyPlan}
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
        sectionType="plan" 
        researchIdea={confirmedResearchIdea} 
        compareButton={
          showCompareButton ? (
            <CompareButton
              visible={true}
              onClick={onCompare}
              section="plan"
              disabled={isProcessing}
            />
          ) : null
        }
      />
    </Box>
  );
};

export default StudyPlan;