import React, { useEffect, useState, useRef } from 'react';
import ReactDOM from 'react-dom';
import { LexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import { styles } from '../styles';

function SimpleSelectionPopup({ onReviseSelection, buttonText = "Revise" }) {
  const [editor] = React.useContext(LexicalComposerContext);
  const [selectionInfo, setSelectionInfo] = useState({
    isVisible: false,
    selectedText: '',
    initialRect: null,        // The rect when selection was made
    initialScrollY: 0         // Window scroll position when selection was made
  });
  
  const popupRef = useRef(null);
  const editorRootRef = useRef(null);
  const portalRootRef = useRef(null);
  
  // Create portal root 
  useEffect(() => {
    const root = document.createElement('div');
    root.id = 'selection-popup-portal';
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
    
    const handleMouseUp = () => {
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
        
        console.log('Selection made:', { 
          rect, 
          scrollY, 
          text
        });
        
        setSelectionInfo({
          isVisible: true,
          selectedText: text,
          initialRect: rect,
          initialScrollY: scrollY
        });
      }, 0);
    };
    
    editorRootRef.current.addEventListener('mouseup', handleMouseUp);
    return () => {
      if (editorRootRef.current) {
        editorRootRef.current.removeEventListener('mouseup', handleMouseUp);
      }
    };
  }, [editor]);
  
  // Update popup position on scroll
  useEffect(() => {
    if (!selectionInfo.isVisible || !popupRef.current) return;
    
    const updatePosition = () => {
      if (!popupRef.current || !selectionInfo.initialRect) return;
      
      // Calculate position relative to viewport, accounting for scroll
      const scrollDelta = window.scrollY - selectionInfo.initialScrollY;
      const rect = selectionInfo.initialRect;
      
      // Position popup above the selection
      const top = rect.top - scrollDelta - popupRef.current.offsetHeight - 8;
      const left = rect.left + (rect.width / 2) - (popupRef.current.offsetWidth / 2);
      
      console.log('Updating position:', {
        scrollY: window.scrollY,
        initialScrollY: selectionInfo.initialScrollY,
        scrollDelta,
        newTop: top,
        newLeft: left
      });
      
      popupRef.current.style.position = 'fixed';
      popupRef.current.style.top = `${top}px`;
      popupRef.current.style.left = `${left}px`;
      popupRef.current.style.zIndex = '9999';
    };
    
    // Initial positioning
    updatePosition();
    
    // Update on scroll
    window.addEventListener('scroll', updatePosition);
    
    return () => {
      window.removeEventListener('scroll', updatePosition);
    };
  }, [selectionInfo.isVisible, selectionInfo.initialRect]);
  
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
      }
    };
    
    document.addEventListener('mousedown', handleOutsideClick);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
    };
  }, [selectionInfo.isVisible]);
  
  // Handle button click
  const handleButtonClick = () => {
    if (selectionInfo.selectedText) {
      onReviseSelection(selectionInfo.selectedText, "rephrase this");
      setSelectionInfo(prev => ({ ...prev, isVisible: false }));
    }
  };
  
  if (!selectionInfo.isVisible || !portalRootRef.current) {
    return null;
  }
  
  return ReactDOM.createPortal(
    <div
      ref={popupRef}
      style={{
        background: 'white',
        boxShadow: '0 2px 10px rgba(0,0,0,0.2)',
        borderRadius: '4px',
        padding: '8px 12px',
        position: 'fixed',
        zIndex: 9999,
        pointerEvents: 'auto'
      }}
    >
      <button
        onClick={handleButtonClick}
        style={{
          background: '#3b82f6',
          color: 'white',
          border: 'none',
          borderRadius: '4px',
          padding: '4px 8px',
          cursor: 'pointer'
        }}
      >
        {buttonText}
      </button>
    </div>,
    portalRootRef.current
  );
}

export default SimpleSelectionPopup;