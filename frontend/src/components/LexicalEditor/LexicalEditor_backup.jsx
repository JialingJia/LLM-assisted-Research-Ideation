import React, { useEffect, useRef } from 'react';
import { LexicalComposer } from '@lexical/react/LexicalComposer';
import { RichTextPlugin } from '@lexical/react/LexicalRichTextPlugin';
import { ContentEditable } from '@lexical/react/LexicalContentEditable';
import { HistoryPlugin } from '@lexical/react/LexicalHistoryPlugin';
import { OnChangePlugin } from '@lexical/react/LexicalOnChangePlugin';
import { LexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import { $getRoot, $createParagraphNode, $createTextNode } from 'lexical';

// Import our simplified popup plugin
import SimpleSelectionPopupPlugin from './plugins/EnhancedSelectionPopup';
import Placeholder from './plugins/Placeholder';
import './editor.css';

// Create an EditorContext for sharing state between components if needed
import { createContext, useState } from 'react';
export const EditorContext = createContext();

const LexicalEditorComponent = ({ 
  content, 
  onChange,
  onReviseSelection,
  placeholder = "Enter text...",
  reviseButtonText = "Revise",
  revisionPlaceholder = "How should this text be revised?",
  popupPosition = "top",
  autoFocus = false,
  isLoading = false,
}) => {
  // Create editor state that can be shared with other components
  const [editorState, setEditorState] = useState({
    isLoaded: false,
    isFocused: false
  });

  // Configuration for the editor
  const initialConfig = {
    namespace: 'SynthesisEditor',
    theme: {
      text: {
        base: 'lexical-text',
        bold: 'lexical-text-bold',
        italic: 'lexical-text-italic',
      },
      paragraph: 'lexical-paragraph',
    },
    onError: (error) => console.error('Lexical Editor Error:', error),
  };

  function InitialContentPlugin({ content }) {
    const [editor] = React.useContext(LexicalComposerContext);
    const initializedRef = React.useRef(false);
    const userHasEditedRef = React.useRef(false);
    
    // Listen for user edits
    React.useEffect(() => {
      if (!editor || userHasEditedRef.current) return;
      
      // Set up listener for user input
      const removeListener = editor.registerUpdateListener(({ editorState, dirtyElements, dirtyLeaves }) => {
        // If elements or leaves are dirty, user has edited
        if ((dirtyElements.size > 0 || dirtyLeaves.size > 0) && initializedRef.current) {
          userHasEditedRef.current = true;
          // Remove listener once we know user has edited
          removeListener();
        }
      });
      
      return removeListener;
    }, [editor]);
    
    // Initialize content (only once)
    React.useEffect(() => {
      // Skip if: no editor, no content, already initialized, or user has edited
      if (!editor || !content || initializedRef.current || userHasEditedRef.current) {
        return;
      }
      
      console.log("Initializing editor with content - ONE TIME ONLY");
      
      // Mark as initialized immediately to prevent double initialization
      initializedRef.current = true;
      
      setTimeout(() => {
        editor.update(() => {
          const root = $getRoot();
          // Only initialize if empty
          if (root.getTextContent().trim() === '') {
            // Split content into paragraphs
            const paragraphs = content.split(/\n+/);
            
            paragraphs.forEach(paragraphText => {
              if (!paragraphText.trim()) return;
              
              const paragraph = $createParagraphNode();
              paragraph.append($createTextNode(paragraphText));
              root.append(paragraph);
            });
          }
        });
      }, 100);
    }, [editor, content]);
    
    return null;
  }

  // Handle content changes in the editor
  const handleEditorChange = (editorState) => {
    editorState.read(() => {
      const root = $getRoot();
      const textContent = root.getTextContent();
      onChange(textContent);
    });
  };

  // Force focus on the editor when it mounts
  const editorRef = useRef(null);
  
  useEffect(() => {
    // Skip focusing if content is still loading from API
    if (autoFocus && !isLoading) {
      // Wait longer than 100ms to ensure content is fully rendered
      const timer = setTimeout(() => {
        if (editorRef.current) {
          const contentEditableElement = editorRef.current.querySelector('[contenteditable="true"]');
          if (contentEditableElement) {
            // Use focus() with a slight delay to avoid race conditions
            contentEditableElement.focus();
            
            // Set cursor at the end of the content
            const selection = window.getSelection();
            const range = document.createRange();
            
            try {
              // Try to position cursor at the end of content
              const lastChild = contentEditableElement.lastChild;
              if (lastChild) {
                if (lastChild.nodeType === Node.TEXT_NODE) {
                  range.setStart(lastChild, lastChild.length);
                  range.setEnd(lastChild, lastChild.length);
                } else {
                  range.selectNodeContents(lastChild);
                  range.collapse(false); // Collapse to end
                }
              } else {
                range.selectNodeContents(contentEditableElement);
                range.collapse(false); // Collapse to end
              }
              
              selection.removeAllRanges();
              selection.addRange(range);
            } catch (err) {
              console.error('Error setting cursor position:', err);
            }
            
            setEditorState(prev => ({ ...prev, isFocused: true }));
          }
        }
      }, 300); // Longer delay to allow API rendering to complete
      
      return () => clearTimeout(timer);
    }
  }, [autoFocus, isLoading, content]);

  // Define basic styles
  const editorStyles = {
    editor: {
      position: 'relative',
      width: '100%',
      height: '100%',
      minHeight: '150px',
      border: '1px solid #e5e7eb',
      borderRadius: '4px',
      display: 'flex',
      flexDirection: 'column',
      overflow: 'hidden',
    },
    contentEditable: {
      flex: 1,
      padding: '12px',
      outline: 'none',
      fontSize: '15px',
      lineHeight: 1.5,
      fontFamily: 'inherit',
      overflow: 'auto',
      textAlign: 'left',
      alignSelf: 'stretch',
      width: '97%',
      height: '100%',
    },
    placeholder: {
      color: '#9ca3af',
      position: 'absolute',
      top: '12px',
      left: '12px',
      pointerEvents: 'none',
      fontSize: '15px',
      lineHeight: '1.5',
      fontFamily: 'inherit',
      padding: 0,
    }
  };

  return (
    <EditorContext.Provider value={{ editorState, setEditorState }}>
      <LexicalComposer initialConfig={initialConfig}>
        <div 
          className="editor-container" 
          style={editorStyles.editor} 
          ref={editorRef}
        >
          <RichTextPlugin
            contentEditable={
              <ContentEditable style={editorStyles.contentEditable} />
            }
            placeholder={<Placeholder style={editorStyles.placeholder} placeholder={placeholder} />}
          />
          <HistoryPlugin />
          <OnChangePlugin onChange={handleEditorChange} />
          {onReviseSelection && (
            <SimpleSelectionPopupPlugin 
              onReviseSelection={onReviseSelection} 
              buttonText={reviseButtonText}
              placeholder={revisionPlaceholder}
            />
          )}
          <InitialContentPlugin 
            content={content}
            key={content} 
          />
        </div>
      </LexicalComposer>
    </EditorContext.Provider>
  );
};

export default LexicalEditorComponent;