import React, { useState, useEffect, useRef } from 'react';
import {
  Typography,
  Box,
  Button,
  Stack,
  CircularProgress,
  Checkbox,
  Skeleton
} from '@mui/joy';
import SaveIcon from '@mui/icons-material/Save';
import LexicalEditorComponent from './LexicalEditor/LexicalEditorComponent';
import InstructionPopup from './InstructionPopup';
import { trackEditorSave } from './analytics';
import { embeddedSurface } from '../theme';

// Styles defined as objects to improve readability and reusability
const styles = {
  editorContainer: {
    display: 'flex',
    flexDirection: 'column',
    width: '100%',
    height: 'auto',
    boxSizing: 'border-box',
    // One soft surface around the toolbar, text and actions
    ...embeddedSurface,
    overflow: 'hidden', // Hide overflow at container level
  },
  loadingContainer: {
    display: 'flex', 
    justifyContent: 'center', 
    alignItems: 'center', 
    height: '100%',
    width: '100%'
  },
  actionBar: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    p: 1,
  }
};

const SynthesisEditor = ({
  synthesis = '',
  formattedSynthesis: externalEditableSynthesis,
  setEditableSynthesis: externalSetEditableSynthesis,
  onSave,
  onSaveContent, // Add support for this alternative prop name
  onRevise,
  onSync,
  onCreateSnapshot,
  isEditing = false,
  isProcessing = false,
  processing = false,
  synthesizing = false,
  syncButtonText = "Sync with following steps",
  reviseButtonText = "Instruct AI to revise",
  references = '', 
  formattedReferences = '',
  citationMap = {},
  isApiUpdate = false,
  allowContentEditing = true,
  allowLLMInstructions = true,
  allowTextRevise = true,
  compareButton,
  sectionType = "unknown",
  researchIdea = "",
}) => {
  // Internal state for content
  const [internalEditableSynthesis, setInternalEditableSynthesis] = useState(synthesis);
  
  // Track whether content has been edited and needs saving
  const [isEdited, setIsEdited] = useState(false);
  
  // Flag to identify API updates vs user edits
  const [internalIsApiUpdate, setInternalIsApiUpdate] = useState(false);

  // Track previous state for detecting API updates
  const prevStateRef = useRef({
    synthesis,
    processing,
    synthesizing
  });

  // Determine which state to use (external or internal)
  const editableSynthesis = externalEditableSynthesis !== undefined ? 
    externalEditableSynthesis : internalEditableSynthesis;
  const setEditableSynthesis = externalSetEditableSynthesis || setInternalEditableSynthesis;

  useEffect(() => {
    console.log("isEdited changed to:", isEdited);
  }, [isEdited]);
  
  // Sync the parent's isApiUpdate prop with internal state
  useEffect(() => {
    console.log("Parent isApiUpdate changed:", isApiUpdate);
    if (isApiUpdate) {
      console.log("Syncing parent isApiUpdate to internal state");
      // Force both flags to reset immediately
      setInternalIsApiUpdate(true);
      setIsEdited(false);
      
      // After a short delay, force a re-check
      setTimeout(() => {
        console.log("Re-checking isEdited state:", isEdited);
        setIsEdited(false); // Ensure isEdited stays false
      }, 600);
    }
  }, [isApiUpdate]);

  // Update internal state when synthesis changes from props
  // useEffect(() => {
  //   const prevState = prevStateRef.current;
    
  //   if (synthesis !== prevState.synthesis && (internalIsApiUpdate || !isEdited)) {
  //     console.log("Detected API update:", {
  //       prevSynthesis: prevState.synthesis?.length,
  //       newSynthesis: synthesis?.length,
  //       processing,
  //       synthesizing
  //     });
      
  //     // Flag as API update
  //     setInternalIsApiUpdate(true);
  //     console.log("APiUpdate:", internalIsApiUpdate);
      
  //     // Update editable synthesis
  //     setEditableSynthesis(synthesis);
  //     setInternalEditableSynthesis(synthesis);
      
  //     // Reset edited flag since we have new content
  //     setIsEdited(false);
  //   } else {
  //     // For regular updates, just update the reference
  //     setInternalIsApiUpdate(false);
  //     // setIsEdited(false);
  //     // setEditableSynthesis(synthesis);
  //     // setInternalEditableSynthesis(synthesis);
  //   }
    
  //   // Update reference
  //   prevStateRef.current = {
  //     synthesis,
  //     processing,
  //     synthesizing
  //   };
  // }, [synthesis, processing, synthesizing, setEditableSynthesis, internalIsApiUpdate, isEdited]);

  // Handle content changes in editor (without autosave)
  const handleEditorChange = (newContent) => {
    console.log("Editor changed, new content length:", newContent?.length);
    
    // Update both internal and external state if provided
    setInternalEditableSynthesis(newContent);
    if (externalSetEditableSynthesis) {
      externalSetEditableSynthesis(newContent);
    }
    
    // Mark as edited
    setIsEdited(true);
    
    // Clear API update flag for user edits
    setInternalIsApiUpdate(false);
  };
  
  // Handle save button click
  const handleSave = () => {

    trackEditorSave();

    console.log("SAVE DEBUG:", {
      editableSynthesis: editableSynthesis,
      internalEditableSynthesis: internalEditableSynthesis,
      externalEditableSynthesis: externalEditableSynthesis,
      synthesis: synthesis,
      length: editableSynthesis?.length
    });
    
    // Get the current content to save - use the most up-to-date version
    const contentToSave = internalEditableSynthesis;
    
    // Support both onSave and onSaveContent prop names for better compatibility
    if (onSave) {
      // Call the parent's onSave handler with the current edited content
      onSave(contentToSave);
    } else if (onSaveContent) {
      // Support for ResearchGoals.jsx which uses onSaveContent
      onSaveContent(contentToSave);
    }
    
    // Reset edited flag since we've saved
    setIsEdited(false);
    setInternalIsApiUpdate(false);
  };

  // Handle instruction submission from popup
  const handleInstructionSubmit = (instruction) => {
    if (onRevise && instruction.trim()) {

      if (onCreateSnapshot) {
        onCreateSnapshot();
      }

      // Flag as API update for next content change
      setInternalIsApiUpdate(true);
      onRevise(instruction);
    }
  };

  // Handle revising a selected portion of text
  const handleReviseSelection = (selectedText, instruction) => {
    if (onRevise) {
      // Flag as API update for next content change
      setInternalIsApiUpdate(true);
      onRevise(instruction, selectedText);
    }
  };

  // Get the content to display based on the current state
  // const getContentToDisplay = () => {
  //   // If we have content and we're in an API update, prioritize showing it
  //   if (internalIsApiUpdate && (editableSynthesis || synthesis)) {
  //     return editableSynthesis || synthesis;
  //   }
    
  //   // For loading states without content, show empty
  //   if ((processing || synthesizing) && !editableSynthesis && !synthesis) {
  //     return '';
  //   }
    
  //   // Otherwise use the normal display logic
  //   return editableSynthesis !== undefined ? editableSynthesis : '';
  // };

  const getContentToDisplay = () => {
    console.log("Getting content to display:", {
      processing, synthesizing, isApiUpdate, internalIsApiUpdate,
      editableSynthesis: editableSynthesis?.length,
      synthesis: synthesis?.length
    });
    
    // Always prioritize showing the latest API content when an update is happening
    if (internalIsApiUpdate) {
      console.log("API update in progress - prioritizing latest content");
      return editableSynthesis || synthesis || '';
    }
    
    // For loading states without API updates, show empty
    // if ((processing || synthesizing) && !internalIsApiUpdate) {
    //   return '';
    // }

    if ((processing || synthesizing) && !internalIsApiUpdate) {
      return synthesis || editableSynthesis || '';
    }
    
    // When editing, use the editableSynthesis
    if (isEditing) {
      return editableSynthesis || '';
    }
    
    // Otherwise, show the most appropriate content
    return editableSynthesis || synthesis || '';
  };

  return (
    <Box sx={styles.editorContainer}>
      {/* Editor or Loading Indicator */}
      <Box sx={{ 
        flex: 1, 
        position: 'relative',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden'
      }}>
        {processing || synthesizing ? (
          <Box sx={{ 
            flex: 1,
            display: 'flex', 
            flexDirection: 'column',
            gap: 2,
            p: 2,
            width: '100%'
          }}>
          {/* <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
            <CircularProgress size="sm" sx={{ mr: 2 }} />
            <Typography level="body-sm">
              {processing ? 'Processing content...' : 'Generating content...'}
            </Typography>
          </Box> */}      
          <Skeleton variant="text" level="h3" width="70%" />
          <Skeleton variant="text" level="body-sm" width="90%" />
          <Skeleton variant="text" level="body-sm" width="85%" />
          <Skeleton variant="text" level="body-sm" width="80%" />
          <Skeleton variant="text" level="body-sm" width="88%" />
          <Skeleton variant="text" level="body-sm" width="75%" />
          <Skeleton variant="text" level="body-sm" width="82%" />
          <Skeleton variant="text" level="body-sm" width="78%" />
          </Box>
        ) : (
          <LexicalEditorComponent
            content={getContentToDisplay()}
            onChange={handleEditorChange}
            onReviseSelection={handleReviseSelection}
            autoFocus={false} // Explicitly disable auto-focus
            isLoading={processing || synthesizing} // Pass loading state
            isApiUpdate={internalIsApiUpdate} // Pass the API update flag
            readOnly={!allowContentEditing}
            placeholder={allowContentEditing ? 'Start writing, or generate a draft…' : ''}
            sectionType={sectionType}
            researchIdea={researchIdea}
            allowTextRevise={allowTextRevise} 
          />
        )}
      </Box>
      
      {/* Action Bar */}
      <Box sx={styles.actionBar}>
        {/* Left Side - Instruction Popup */}
        <Box sx={{ display: 'flex', width:"100%", justifyContent:"space-between", alignItems: 'center' }}>
          <Box>
            {compareButton}
          </Box>
          {(allowContentEditing || allowLLMInstructions) && (
          <Box sx={{ display: 'flex', alignItems: 'center' }}>
            <InstructionPopup
              onSubmit={handleInstructionSubmit}
              disabled={!synthesis || processing || synthesizing}
              buttonText={reviseButtonText}
              placeholderText="E.g., Make it more concise, add technical details..."
            />
            
            {/* Save Button */}
            <Button
              size="sm"
              variant={isEdited ? "solid" : "plain"}
              color="primary"
              onClick={handleSave}
              disabled={!isEdited || processing || synthesizing || !allowContentEditing}
              sx={{ ml: 1 }}
            >
              Save
            </Button>
          </Box>
          )}
        </Box>
      </Box>
    </Box>
  );
};

export default SynthesisEditor;