import React, { useEffect, useState, useRef } from 'react';
import ReactDOM from 'react-dom';
import { LexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import { $getSelection, $isRangeSelection } from 'lexical';
import { styles } from '../styles';

function EnhancedSelectionPopupPlugin({ 
  onReviseSelection,
  buttonText = "Revise",
  placeholder = "How should this text be revised?",
  position = "top"
}) {
  const [editor] = React.useContext(LexicalComposerContext);
  const [selectionInfo, setSelectionInfo] = useState({
    isVisible: false,
    selectedText: '',
    initialRect: null,        // The rect when selection was made
    initialScrollY: 0         // Window scroll position when selection was made
  });
  const [popupStage, setPopupStage] = useState(1); // 1 = button, 2 = input
  const [instruction, setInstruction] = useState('');
  
  // Refs for DOM elements
  const popupRef = useRef(null);
  const arrowRef = useRef(null);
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
        if (!selection || selection.rangeCount === 0 || selection.isCollapsed) return;
        
        const range = selection.getRangeAt(0);
        const text = selection.toString().trim();
        
        if (!text) return;
        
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
        
        setSelectionInfo({
          isVisible: true,
          selectedText: text,
          initialRect: rect,
          initialScrollY: scrollY
        });
        setPopupStage(1);
        setInstruction('');
      }, 0);
    };
    
    // Register Lexical update listener to check if selection is removed
    const removeUpdateListener = editor.registerUpdateListener(
      ({ editorState }) => {
        editorState.read(() => {
          const selection = $getSelection();
          if (!$isRangeSelection(selection) || selection.isCollapsed()) {
            if (selectionInfo.isVisible) {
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
  }, [editor, selectionInfo.isVisible]);
  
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
      
      // Position arrow
      if (arrowRef.current) {
        let arrowTop = '90%';
        let arrowLeft = '50%';
        let transform = 'translate(-50%, 0) rotate(45deg)';
        let staticSide = 'bottom';
        
        if (position === "bottom") {
          arrowTop = '0';
          arrowLeft = '50%';
          transform = 'translate(-50%, -50%) rotate(45deg)';
          staticSide = 'top';
        } else if (position === "left") {
          arrowTop = '50%';
          arrowLeft = '100%';
          transform = 'translate(0, -50%) rotate(45deg)';
          staticSide = 'right';
        } else if (position === "right") {
          arrowTop = '50%';
          arrowLeft = '0';
          transform = 'translate(-50%, -50%) rotate(45deg)';
          staticSide = 'left';
        }
        
        arrowRef.current.style.position = 'absolute';
        arrowRef.current.style.top = arrowTop;
        arrowRef.current.style.left = arrowLeft;
        arrowRef.current.style.transform = transform;
        arrowRef.current.style[staticSide] = '-4px';
      }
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
        !editorRootRef.current.contains(e.target)
      ) {
        setSelectionInfo(prev => ({ ...prev, isVisible: false }));
        setPopupStage(1);
      }
    };
    
    document.addEventListener('mousedown', handleOutsideClick);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
    };
  }, [selectionInfo.isVisible]);
  
  // Focus input in stage 2
  useEffect(() => {
    if (selectionInfo.isVisible && popupStage === 2 && inputRef.current) {
      const timerId = setTimeout(() => {
        inputRef.current.focus();
      }, 50);
      
      return () => clearTimeout(timerId);
    }
  }, [selectionInfo.isVisible, popupStage]);
  
  // Handle revise button click
  const handleReviseButtonClick = () => {
    setPopupStage(2);
  };
  
  // Handle instruction submission
  const handleInstructionSubmit = () => {
    if (selectionInfo.selectedText) {
      onReviseSelection(
        selectionInfo.selectedText,
        instruction.trim() || "rephrase this"
      );
      
      // Reset state
      setSelectionInfo(prev => ({ ...prev, isVisible: false }));
      setInstruction('');
      setPopupStage(1);
    }
  };
  
  // Handle keyboard events
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleInstructionSubmit();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      if (popupStage === 2) {
        setPopupStage(1); // Back to button stage
      } else {
        setSelectionInfo(prev => ({ ...prev, isVisible: false }));
      }
    }
  };
  
  // Don't render anything if not visible or no portal root
  if (!selectionInfo.isVisible || !portalRootRef.current) {
    return null;
  }
  
  // Render popup through portal
  return ReactDOM.createPortal(
    <div
      ref={popupRef}
      style={{
        ...styles.selectionPopup,
        position: 'fixed',
        zIndex: 9999,
        pointerEvents: 'auto', // Re-enable pointer events for the popup
      }}
      onClick={(e) => e.stopPropagation()}
    >
      <div ref={arrowRef} style={styles.popupArrow} />
      
      {popupStage === 1 ? (
        <button
          style={styles.reviseButton}
          onClick={handleReviseButtonClick}
        >
          {buttonText}
        </button>
      ) : (
        <div style={styles.inputContainer}>
          <input
            ref={inputRef}
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            style={styles.popupInput}
            autoFocus
          />
          
          <button
            style={styles.reviseButton}
            onClick={handleInstructionSubmit}
          >
            Send
          </button>
        </div>
      )}
    </div>,
    portalRootRef.current
  );
}

export default EnhancedSelectionPopupPlugin;