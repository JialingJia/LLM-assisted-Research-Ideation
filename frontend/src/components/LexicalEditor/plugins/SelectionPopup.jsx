import React, { useEffect, useState, useRef } from 'react';
import ReactDOM from 'react-dom';
import { LexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import { $getSelection, $isRangeSelection } from 'lexical';
import { styles } from '../styles';

// Import Joy UI components
import {
  Button,
  Input,
  Box,
  Typography,
  IconButton,
  CircularProgress
} from '@mui/joy';
import SendIcon from '@mui/icons-material/Send';
import CloseIcon from '@mui/icons-material/Close';
import MapsUgcIcon from '@mui/icons-material/MapsUgcOutlined';

function SelectionPopupPlugin({ 
  onReviseSelection,
  buttonText = "Revise",
  placeholder = "How should this text be revised?",
  position = "top"
}) {
  const [editor] = React.useContext(LexicalComposerContext);
  const [selectionInfo, setSelectionInfo] = useState({
    isVisible: false,
    selectedText: '',
    initialRect: null,
    initialScrollY: 0,
    cursorOffset: 0
  });
  const [popupStage, setPopupStage] = useState(1); // 1 = button, 2 = input
  const [instruction, setInstruction] = useState('');
  const [isLoading, setIsLoading] = useState(false); // New loading state
  
  // Refs for DOM elements
  const popupRef = useRef(null);
  const inputRef = useRef(null);
  const editorRootRef = useRef(null);
  const portalRootRef = useRef(null);
  
  // Create portal root 
  useEffect(() => {
    const root = document.createElement('div');
    root.id = 'selection-popup-portal';
    root.style.position = 'fixed';
    root.style.top = '0';
    root.style.left = '0';
    root.style.width = '100%';
    root.style.height = '100%';
    root.style.pointerEvents = 'none';
    root.style.zIndex = '9999';
    
    document.body.appendChild(root);
    portalRootRef.current = root;
    
    return () => {
      document.body.removeChild(root);
    };
  }, []);
  
  // Store editor root element
  useEffect(() => {
    if (editor) {
      editorRootRef.current = editor.getRootElement();
    }
  }, [editor]);
  
  // Handle selection
  useEffect(() => {
    if (!editorRootRef.current) return;
    
    const handleMouseUp = (event) => {
      // Skip if clicking inside popup
      if (popupRef.current && popupRef.current.contains(event.target)) {
        return;
      }
      
      setTimeout(() => {
        const selection = window.getSelection();
        if (!selection || selection.rangeCount === 0) return;
        
        const range = selection.getRangeAt(0);
        const text = selection.toString().trim();
        
        // Check if selection is in our editor
        let node = range.commonAncestorContainer;
        let isInEditor = false;
        while (node) {
          if (node === editorRootRef.current) {
            isInEditor = true;
            break;
          }
          node = node.parentNode;
        }
        
        if (!isInEditor) return;
        
        // Get initial rect and scroll position
        const rect = range.getBoundingClientRect();
        const scrollY = window.scrollY;
        
        // Calculate cursor position / offset for insertion mode
        let cursorOffset = 0;
        
        // If it's a cursor position (no selection), get cursor offset
        if (text.length === 0) {
          // Get the cursor position using Lexical editor state
          editor.update(() => {
            const selection = $getSelection();
            if ($isRangeSelection(selection) && selection.isCollapsed()) {
              // Get the offset from the beginning of the document
              const anchor = selection.anchor;
              cursorOffset = anchor.offset;
              
              // If the cursor is in a node that's not at the beginning of the document,
              // we need to add the length of all preceding text
              let currentNode = anchor.getNode();
              
              // Traverse up to get parent paragraph
              let parentParagraph = currentNode;
              while (parentParagraph && parentParagraph.getType() !== 'paragraph') {
                parentParagraph = parentParagraph.getParent();
              }
              
              if (parentParagraph) {
                // Get all preceding paragraphs and their text
                const root = parentParagraph.getParent();
                if (root) {
                  const children = root.getChildren();
                  let totalOffset = 0;
                  
                  for (const child of children) {
                    if (child === parentParagraph) {
                      // Add the current node's offset
                      totalOffset += cursorOffset;
                      break;
                    }
                    // Add length of preceding paragraph + 1 for newline
                    totalOffset += child.getTextContent().length + 1;
                  }
                  
                  cursorOffset = totalOffset;
                }
              }
            }
          });
        }
        
        // Show popup for both selection and cursor positions
        setSelectionInfo({
          isVisible: true,
          selectedText: text, // May be empty string if just cursor
          initialRect: rect,
          initialScrollY: scrollY,
          isCursorOnly: text.length === 0, // Flag to track if this is just cursor
          cursorOffset: cursorOffset // Store the cursor position
        });
        setPopupStage(1);
        setInstruction('');
        setIsLoading(false); // Reset loading state
      }, 0);
    };
    
    // Register Lexical update listener to check if selection is removed
    const removeUpdateListener = editor.registerUpdateListener(
      ({ editorState }) => {
        editorState.read(() => {
          const selection = $getSelection();
          if (!$isRangeSelection(selection) || selection.isCollapsed()) {
            if (selectionInfo.isVisible && !isLoading) { // Don't hide if loading
              setSelectionInfo(prev => ({ ...prev, isVisible: false }));
            }
          }
        });
      }
    );
    
    editorRootRef.current.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      if (editorRootRef.current) {
        editorRootRef.current.removeEventListener('mouseup', handleMouseUp);
      }
      removeUpdateListener();
    };
  }, [editor, selectionInfo.isVisible, isLoading]);
  
  // Update popup position on scroll or when selection changes
  useEffect(() => {
    if (!selectionInfo.isVisible || !popupRef.current) return;
    
    const updatePosition = () => {
      if (!popupRef.current || !selectionInfo.initialRect) return;
      
      // Get current dimensions of popup
      const popupWidth = popupRef.current.offsetWidth;
      const popupHeight = popupRef.current.offsetHeight;
      
      // Calculate position relative to viewport, accounting for scroll
      const scrollDelta = window.scrollY - selectionInfo.initialScrollY;
      const rect = selectionInfo.initialRect;
      
      // Default positioning (above selection)
      let top = rect.top - scrollDelta - popupHeight - 8;
      let left = rect.left + (rect.width / 2) - (popupWidth / 2);
      
      // Position based on preference
      if (position === "bottom") {
        top = rect.bottom - scrollDelta + 8;
      } else if (position === "left") {
        top = rect.top - scrollDelta + (rect.height / 2) - (popupHeight / 2);
        left = rect.left - popupWidth - 8;
      } else if (position === "right") {
        top = rect.top - scrollDelta + (rect.height / 2) - (popupHeight / 2);
        left = rect.right + 8;
      }
      
      // Ensure popup stays within viewport
      if (left < 10) left = 10;
      if (left + popupWidth > window.innerWidth - 10) {
        left = window.innerWidth - popupWidth - 10;
      }
      if (top < 10) top = 10;
      if (top + popupHeight > window.innerHeight - 10) {
        top = window.innerHeight - popupHeight - 10;
      }
      
      // Apply position
      popupRef.current.style.position = 'fixed';
      popupRef.current.style.top = `${top}px`;
      popupRef.current.style.left = `${left}px`;
    };
    
    // Initial positioning
    updatePosition();
    
    // Update on scroll and resize
    window.addEventListener('scroll', updatePosition);
    window.addEventListener('resize', updatePosition);
    
    return () => {
      window.removeEventListener('scroll', updatePosition);
      window.removeEventListener('resize', updatePosition);
    };
  }, [selectionInfo.isVisible, selectionInfo.initialRect, position, popupStage]);
  
  // Handle outside click to dismiss
  useEffect(() => {
    if (!selectionInfo.isVisible) return;
    
    const handleOutsideClick = (e) => {
      if (
        popupRef.current && 
        !popupRef.current.contains(e.target) &&
        editorRootRef.current && 
        !editorRootRef.current.contains(e.target) &&
        !isLoading // Don't dismiss if loading
      ) {
        setSelectionInfo(prev => ({ ...prev, isVisible: false }));
        setPopupStage(1);
      }
    };
    
    document.addEventListener('mousedown', handleOutsideClick);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
    };
  }, [selectionInfo.isVisible, isLoading]);
  
  // Focus input in stage 2
  useEffect(() => {
    if (selectionInfo.isVisible && popupStage === 2 && inputRef.current) {
      const timerId = setTimeout(() => {
        inputRef.current.focus();
      }, 50);
      
      return () => clearTimeout(timerId);
    }
  }, [selectionInfo.isVisible, popupStage]);

  // Effect to hide popup when editor is empty or when scrolling
  useEffect(() => {
    if (!selectionInfo.isVisible || !editor) return;
    
    // Function to check if editor is empty
    const isEditorEmpty = () => {
      let isEmpty = false;
      
      try {
        // Try to get content through editor's root element
        const rootElement = editor.getRootElement();
        if (rootElement) {
          const content = rootElement.textContent || '';
          isEmpty = !content.trim();
        } else {
          // Fallback to the editorRootRef if available
          if (editorRootRef.current) {
            const content = editorRootRef.current.textContent || '';
            isEmpty = !content.trim();
          }
        }
      } catch (e) {
        console.error('Error checking editor content:', e);
      }
      
      return isEmpty;
    };
    
    // Function to hide popup
    const hidePopup = () => {
      if (!isLoading) { // Don't hide if loading
        setSelectionInfo(prev => ({ ...prev, isVisible: false }));
        setPopupStage(1);
      }
    };
    
    // Combined handler for scroll events
    const handleScroll = () => {
      // Hide popup on scroll, but not during loading
      if (!isLoading) {
        hidePopup();
      }
    };
    
    // Handler for editor updates
    const checkEditorContent = () => {
      // Hide popup if editor is empty
      if (isEditorEmpty() && !isLoading) {
        console.log('Editor is empty - hiding popup');
        hidePopup();
      }
    };
    
    // Register scroll event listener
    window.addEventListener('scroll', handleScroll);
    
    // Register editor update listener to check content
    const removeUpdateListener = editor.registerUpdateListener(() => {
      checkEditorContent();
    });
    
    // Initial check
    checkEditorContent();
    
    // Clean up
    return () => {
      window.removeEventListener('scroll', handleScroll);
      removeUpdateListener();
    };
  }, [selectionInfo.isVisible, editor, setSelectionInfo, setPopupStage, isLoading]);
  
  // Handle revise button click
  const handleReviseButtonClick = () => {
    setPopupStage(2);
  };
  
  // Handle instruction submission
  const handleInstructionSubmit = async () => {
    if (instruction.trim()) {
      // Set loading state
      setIsLoading(true);
      
      // Calculate isInsertMode based on whether text is selected
      const isInsertMode = !selectionInfo.selectedText || selectionInfo.selectedText.trim() === '';
      
      try {
        // Call the parent handler with the correct isInsertMode value and cursor position
        // Wrap this in a Promise if it's not already returning one
        await Promise.resolve(
          onReviseSelection(
            selectionInfo.selectedText,
            instruction.trim(),
            isInsertMode,
            selectionInfo.cursorOffset // Pass cursor position to parent handler
          )
        );
        
        // Reset state after successful completion
        setSelectionInfo(prev => ({ ...prev, isVisible: false }));
        setInstruction('');
        setPopupStage(1);
      } catch (error) {
        console.error('Error during revision:', error);
        // You could add error handling UI here
      } finally {
        // Always reset loading state
        setIsLoading(false);
      }
    }
  };
  
  // Handle keyboard events
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!isLoading) { // Prevent submission while loading
        handleInstructionSubmit();
      }
    } else if (e.key === 'Escape') {
      e.preventDefault();
      if (!isLoading) { // Prevent dismissal while loading
        if (popupStage === 2) {
          setPopupStage(1); // Back to button stage
        } else {
          setSelectionInfo(prev => ({ ...prev, isVisible: false }));
        }
      }
    }
  };
  
  // Don't render anything if not visible or no portal root
  if (!selectionInfo.isVisible || !portalRootRef.current) {
    return null;
  }
  
  // Render popup through portal with Joy UI components
  return ReactDOM.createPortal(
    <Box
      ref={popupRef}
      sx={{
        position: 'fixed',
        zIndex: 9999,
        pointerEvents: 'auto',
        bgcolor: 'background.surface',
        borderRadius: 'md',
        boxShadow: 'md',
        p: 0.5,
        minWidth: popupStage === 2 ? 300 : 'auto',
        borderColor: 'divider',
        backdropFilter: 'blur(8px)',
        display: 'flex',
        flexDirection: 'column',
        transition: 'all 0.2s ease',
        overflow: 'hidden',
      }}
      onClick={(e) => e.stopPropagation()}
    >
      <Box />
      {popupStage === 1 ? (
        // Stage 1: Button
        <Button
          variant="soft"
          color="primary"
          onClick={handleReviseButtonClick}
          size="sm"
          startDecorator={<MapsUgcIcon />}
        >
          {selectionInfo.selectedText ? buttonText : "Insert"}
        </Button>
      ) : (
        // Stage 2: Input field
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, width: '100%' }}>
          <Input
            ref={inputRef}
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            size="sm"
            sx={{ flex: 1 }}
            autoFocus
            variant="outlined"
            endDecorator={
              <IconButton 
                size="sm" 
                variant="plain" 
                color="neutral" 
                onClick={() => setInstruction('')}
                sx={{ display: instruction ? 'inline-flex' : 'none' }}
              >
                <CloseIcon fontSize="small" />
              </IconButton>
            }
          />
          
          <Button
            size="sm"
            color="primary"
            onClick={handleInstructionSubmit}
            disabled={!instruction.trim() || isLoading}
            startDecorator={isLoading ? <CircularProgress size="sm" /> : <SendIcon />}
          >
            {"Send"}
          </Button>
        </Box>
      )}
    </Box>,
    portalRootRef.current
  );
}

export default SelectionPopupPlugin;