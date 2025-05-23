// LexicalEditor/hooks/useSelectionState.js
import { useState, useCallback, useRef } from 'react';

export function useSelectionState() {
  const [selectionState, setSelectionState] = useState({
    isVisible: false,
    selectedText: '',
    selectionRect: null,
  });
  
  // Keep a reference to the last valid selection range
  const lastSelectionRangeRef = useRef(null);
  
  // Function to update selection state
  const updateSelectionState = useCallback(() => {
    const selection = window.getSelection();
    
    if (selection && selection.rangeCount > 0 && !selection.isCollapsed) {
      const range = selection.getRangeAt(0);
      const selectedText = selection.toString();
      
      if (selectedText.trim().length > 0) {
        // Store the range for future reference (for repositioning after scroll)
        lastSelectionRangeRef.current = range.cloneRange(); // Clone to preserve it
        
        const rect = range.getBoundingClientRect();
        
        return {
          isVisible: true,
          selectedText,
          selectionRect: rect,
          selectionRange: lastSelectionRangeRef.current,
        };
      }
    }
    
    return null;
  }, []);
  
  // Function to hide selection popup
  const hideSelectionPopup = useCallback(() => {
    setSelectionState({
      isVisible: false,
      selectedText: '',
      selectionRect: null,
    });
  }, []);
  
  // Function to get the current selection rectangle
  // This is useful for repositioning after scroll events
  const getCurrentSelectionRect = useCallback(() => {
    // First try to get the current selection
    const selection = window.getSelection();
    if (selection && selection.rangeCount > 0 && !selection.isCollapsed) {
      const currentSelectedText = selection.toString();
      
      // If current selection matches our stored text, use its rect
      if (currentSelectedText.trim() === selectionState.selectedText.trim()) {
        return selection.getRangeAt(0).getBoundingClientRect();
      }
    }
    
    // If that fails but we have stored a range, use that
    if (lastSelectionRangeRef.current) {
      try {
        return lastSelectionRangeRef.current.getBoundingClientRect();
      } catch (e) {
        console.warn('Error getting rect from stored range:', e);
      }
    }
    
    // Fallback to our stored rect
    return selectionState.selectionRect;
  }, [selectionState.selectedText, selectionState.selectionRect]);
  
  return {
    selectionState,
    setSelectionState,
    updateSelectionState,
    hideSelectionPopup,
    getCurrentSelectionRect,
    lastSelectionRangeRef
  };
}

export default useSelectionState;