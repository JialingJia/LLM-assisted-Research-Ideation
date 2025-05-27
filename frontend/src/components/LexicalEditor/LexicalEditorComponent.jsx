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
  // New prop to identify API updates
  isApiUpdate = false,
  readOnly = false
}) => {
  // Create editor state that can be shared with other components
  const [editorState, setEditorState] = useState({
    isLoaded: false,
    isFocused: false
  });

  // Control editability
  function EditabilityPlugin({ readOnly }) {
    const [editor] = React.useContext(LexicalComposerContext);
    
    // Update editor editability whenever readOnly changes
    React.useEffect(() => {
      if (editor) {
        editor.setEditable(!readOnly);
      }
    }, [editor, readOnly]);
    
    return null;
  }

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

  // Improved content plugin that handles API updates correctly
  function ImprovedContentPlugin({ content, isApiUpdate }) {
    const [editor] = React.useContext(LexicalComposerContext);
    const contentRef = useRef(content);
    const isInitializedRef = useRef(false);
    
    // Initialize editor on first render
    React.useEffect(() => {
      if (!editor) return;
      
      // Always initialize the editor with at least an empty paragraph
      if (!isInitializedRef.current) {
        editor.update(() => {
          const root = $getRoot();
          
          // If root is empty, add an empty paragraph to make it editable
          if (root.getChildrenSize() === 0) {
            root.append($createParagraphNode());
          }
        });
        
        isInitializedRef.current = true;
      }
    }, [editor]);
    
    // Update content when API updates occur or during initial load with content
    React.useEffect(() => {
      if (!editor) return;
      
      // Skip if content hasn't changed and isn't an API update
      if (content === contentRef.current && !isApiUpdate && isInitializedRef.current) {
        return;
      }
      
      // Update content if it's an API update or initial load with content
      if (isApiUpdate || (content && content !== contentRef.current))
      // if ((isApiUpdate || !isInitializedRef.current) && content && content !== contentRef.current) 
        {
        console.log('Updating editor content:', {
          isApiUpdate,
          isInitialized: isInitializedRef.current,
          contentLength: content?.length
        });
        
        editor.update(() => {
          const root = $getRoot();
          
          // Clear existing content
          root.clear();
          
          // Handle empty content
          if (!content || !content.trim()) {
            root.append($createParagraphNode());
            return;
          }
          
          // Split content into paragraphs
          const paragraphs = content.split(/\n+/);
          
          paragraphs.forEach(paragraphText => {
            const paragraph = $createParagraphNode();
            
            // Handle empty paragraphs (line breaks)
            if (!paragraphText.trim()) {
              root.append(paragraph);
              return;
            }
            
            paragraph.append($createTextNode(paragraphText));
            root.append(paragraph);
          });
        });
        
        // Update refs
        contentRef.current = content;
      }
    }, [editor, content, isApiUpdate]);
    
    return null;
  }

  // Handle content changes in the editor
  const handleEditorChange = (editorState) => {
    editorState.read(() => {
      const root = $getRoot();
      const textContent = root.getTextContent();
      // Only trigger onChange if content actually changed and is not an API update
      // if (textContent !== content && !isApiUpdate) {
      //   onChange(textContent);
      // }
      if (textContent !== content) {
        onChange(textContent);
      }
      // onChange(textContent);
    });
  };

  // Force focus on the editor when it mounts
  const editorRef = useRef(null);
  
  useEffect(() => {
    // Skip focusing if content is still loading from API
    if (autoFocus && !isLoading) {
      // Wait longer than 1000ms to ensure content is fully rendered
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
      }, 1000); // Longer delay to allow API rendering to complete
      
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

  // Only force remount the editor when loading state changes
  // This drastically reduces unnecessary remounts
  const editorKey = `editor-${isLoading ? 'loading' : 'editing'}`;

  return (
    <EditorContext.Provider value={{ editorState, setEditorState }}>
      <LexicalComposer initialConfig={initialConfig} key={editorKey}>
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
          {/* {onReviseSelection && (
            <SimpleSelectionPopupPlugin 
              onReviseSelection={onReviseSelection} 
              buttonText={reviseButtonText}
              placeholder={revisionPlaceholder}
            />
          )} */}
          <ImprovedContentPlugin 
            content={content}
            isApiUpdate={isApiUpdate}
          />
          <EditabilityPlugin readOnly={readOnly} />
        </div>
      </LexicalComposer>
    </EditorContext.Provider>
  );
};

export default LexicalEditorComponent;