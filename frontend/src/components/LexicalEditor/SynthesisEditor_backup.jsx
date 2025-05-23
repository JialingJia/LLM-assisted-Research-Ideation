import React, { useState, useEffect, useRef } from 'react';
import {
  Typography,
  Box,
  Button,
  Stack,
  CircularProgress,
  Checkbox
} from '@mui/joy';
import LexicalEditorComponent from './LexicalEditor/LexicalEditorComponent';
import InstructionPopup from './InstructionPopup'; // Import the new component

// Styles defined as objects to improve readability and reusability
const styles = {
  editorContainer: {
    display: 'flex',
    flexDirection: 'column',
    width: '100%',
    height: '400px', // Fixed height
    border: '1px solid var(--joy-palette-divider)',
    borderRadius: 'var(--joy-radius-sm)',
    overflow: 'hidden', // Hide overflow at container level
    marginBottom: '16px',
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
    padding: '8px'
  }
};

const SynthesisEditor = ({
  synthesis = '',
  // formattedSynthesis = '',
  formattedSynthesis: externalEditableSynthesis,
  setEditableSynthesis: externalSetEditableSynthesis,
  onSave,
  onRevise,
  onSync,
  processing = false,
  synthesizing = false,
  syncButtonText = "Sync with following steps",
  reviseButtonText = "Instruct LLM to revise",
  references = '', 
  formattedReferences = '',
  citationMap = {}
}) => {
  // Internal state for content
  const [internalEditableSynthesis, setInternalEditableSynthesis] = useState(synthesis);
  const [saveTimer, setSaveTimer] = useState(null);

  // Determine which state to use (external or internal)
  const editableSynthesis = externalEditableSynthesis !== undefined ? externalEditableSynthesis : internalEditableSynthesis;
  const setEditableSynthesis = externalSetEditableSynthesis || setInternalEditableSynthesis;

  // Update internal state when synthesis changes from props
  useEffect(() => {
    if (externalEditableSynthesis === undefined) {
      setInternalEditableSynthesis(synthesis);
    }
  }, [synthesis, externalEditableSynthesis]);

  // Setup auto-save functionality using debounce
  const autoSave = (content) => {
    if (saveTimer) {
      clearTimeout(saveTimer);
    }
    
    setEditableSynthesis(content);
    
    const timer = setTimeout(() => {
      if (onSave) {
        onSave(content);
      }
    }, 1000); // 1 second debounce
    
    setSaveTimer(timer);
  };
  
  // Clean up timer on unmount
  useEffect(() => {
    return () => {
      if (saveTimer) {
        clearTimeout(saveTimer);
      }
    };
  }, [saveTimer]);

  // Function to handle instruction submission from the popup
  const handleInstructionSubmit = (instruction) => {
    if (onRevise && instruction.trim()) {
      onRevise(instruction);
    }
  };

  // Function to handle revising a selected portion of text
  const handleReviseSelection = (selectedText, instruction) => {
    if (onRevise) {
      onRevise(instruction, selectedText);
    }
  };

  // Get the content to display based on the current state
  const getContentToDisplay = () => {
    // For full replacement operations (API calls), use synthesis directly
    if (processing || synthesizing) {
      return '';
    }
    
    // Otherwise, use the editable content, ensuring we return a string
    return editableSynthesis || '';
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
          <Box sx={styles.loadingContainer}>
            <CircularProgress size="sm" />
            <Typography level="body-sm" sx={{ ml: 2 }}>
              Generating...
            </Typography>
          </Box>
        ) : (
          <LexicalEditorComponent
            content={getContentToDisplay()}
            onChange={(newContent) => autoSave(newContent)}
            onReviseSelection={handleReviseSelection}
            placeholder="Enter synthesis text..."
            autoFocus={false} // Explicitly disable auto-focus
            isLoading={processing || synthesizing} // Pass loading state
          />
        )}
      </Box>
      
      {/* Action Bar */}
      <Box sx={styles.actionBar}>
        {/* Use the new InstructionPopup component */}
        <InstructionPopup
          onSubmit={handleInstructionSubmit}
          disabled={!synthesis || processing || synthesizing}
          buttonText={reviseButtonText}
          placeholderText="E.g., Make it more concise, add technical details..."
        />
        
        {/* Sync Checkbox */}
        {synthesis && (
          <Box sx={{ display: 'flex', alignItems: 'center' }}>
            <Checkbox
              label={syncButtonText}
              size="sm"
              color="primary"
              disabled={!synthesis || processing || synthesizing}
              onChange={(e) => {
                if (e.target.checked && onSync) {
                  onSync();
                }
              }}
            />
          </Box>
        )}
      </Box>
    </Box>
  );
};

export default SynthesisEditor;