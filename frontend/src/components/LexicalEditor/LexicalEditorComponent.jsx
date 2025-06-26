import React, { useEffect, useRef } from 'react';
import { LexicalComposer } from '@lexical/react/LexicalComposer';
import { RichTextPlugin } from '@lexical/react/LexicalRichTextPlugin';
import { ContentEditable } from '@lexical/react/LexicalContentEditable';
import { HistoryPlugin } from '@lexical/react/LexicalHistoryPlugin';
import { OnChangePlugin } from '@lexical/react/LexicalOnChangePlugin';
import { LexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import { useLexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import SelectionPopupPlugin from './plugins/SelectionPopup';
import { $getRoot, $createParagraphNode, $createTextNode, $getSelection, $isRangeSelection, $getNodeByKey, TextNode } from 'lexical';

import Placeholder from './plugins/Placeholder';
import ToolbarPlugin from './plugins/ToolbarPlugin';
import { reviseText } from './revise';
import './editor.css';
import styles, { getPlaceholderStyle } from './styles';
import { trackTextRevision } from '../analytics';
import { createContext, useState } from 'react';
export const EditorContext = createContext();

const LexicalEditorComponent = ({ 
  content, 
  onChange,
  onReviseSelection,
  placeholder = "",
  reviseButtonText = "Revise",
  revisionPlaceholder = "How should this text be revised?",
  popupPosition = "top",
  autoFocus = false,
  isLoading = false,
  isApiUpdate = false,
  readOnly = false,
  sectionType = "unknown",
  researchIdea = "",
  allowTextRevise = true
}) => {
  // Create editor state that can be shared with other components
  const [editorState, setEditorState] = useState({
    isLoaded: false,
    isFocused: false
  });

  const editorInstanceRef = useRef(null);

  // Capture editor instance for direct access
  function CaptureEditorPlugin() {
    const [editor] = useLexicalComposerContext();
    
    useEffect(() => {
      editorInstanceRef.current = editor;
    }, [editor]);
    
    return null;
  }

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
      
      // Capture the active element before updating content
      const activeElement = document.activeElement;
      const wasEditorFocused = activeElement && activeElement.closest('.editor-container');
      
      // Update content if it's an API update or initial load with content
      if (isApiUpdate || (content && content !== contentRef.current)) {
        console.log('Updating editor content:', {
          isApiUpdate,
          isInitialized: isInitializedRef.current,
          contentLength: content?.length
        });
        
        // If this is an API update and the editor wasn't focused, 
        // temporarily make the editor non-editable to prevent focus changes
        let wasEditable = true;
        if (isApiUpdate && !wasEditorFocused) {
          wasEditable = editor.isEditable();
          editor.setEditable(false);
        }
        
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
        
        // If we temporarily made the editor non-editable, restore its state
        if (isApiUpdate && !wasEditorFocused && wasEditable) {
          // Use setTimeout to ensure the content update completes first
          setTimeout(() => {
            editor.setEditable(wasEditable);
            
            // If another element had focus, make sure it keeps focus
            if (activeElement && activeElement !== document.body) {
              setTimeout(() => {
                if (document.activeElement !== activeElement) {
                  activeElement.focus();
                }
              }, 0);
            }
          }, 0);
        }
      }
    }, [editor, content, isApiUpdate]);
    
    return null;
  }

  // Handle content changes in the editor
  const handleEditorChange = (editorState) => {
    editorState.read(() => {
      const root = $getRoot();
      const textContent = root.getTextContent();
      if (textContent !== content) {
        onChange(textContent);
      }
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
      }, 0); // Longer delay to allow API rendering to complete
      
      return () => clearTimeout(timer);
    }
  }, [autoFocus, isLoading, content]);

  // Only force remount the editor when loading state changes
  // This drastically reduces unnecessary remounts
  const editorKey = `editor-${isLoading ? 'loading' : 'editing'}`;

  // Improved highlight plugin with better logging and fallbacks
  function HighlightPlugin() {
    const [editor] = useLexicalComposerContext();
    const [highlightedNodes, setHighlightedNodes] = useState([]);
    
    // Debug render to verify state
    console.log('HighlightPlugin rendered with nodes:', highlightedNodes);
    
    // Use effect to add/remove the highlight class
    useEffect(() => {
      if (!editor) {
        console.log('No editor in highlight effect');
        return;
      }
      
      if (highlightedNodes.length === 0) {
        console.log('No nodes to highlight');
        return;
      }
      
      console.log('Highlight effect running with nodes:', highlightedNodes);
      
      // Use a timeout to ensure DOM is updated
      const addClassTimer = setTimeout(() => {
        // Function to add highlight class to DOM nodes
        highlightedNodes.forEach(nodeKey => {
          try {
            // Try to get the DOM element for this node
            const element = editor.getElementByKey(nodeKey);
            console.log(`Element for node ${nodeKey}:`, element);
            
            if (element) {
              // Add inline style as a backup approach
              element.style.backgroundColor = 'rgba(255, 255, 0, 0.4)';
              
              // Also add the class for the animation
              element.classList.add('highlight-added');
              console.log('Added highlight to element:', element);
              
              // Log computed style to debug
              const style = window.getComputedStyle(element);
              console.log('Element styles:', {
                backgroundColor: style.backgroundColor,
                animation: style.animation,
                transition: style.transition
              });
            } else {
              console.error(`Element not found for node key: ${nodeKey}`);
              
              // Try alternate approach - get all nodes and log their keys
              document.querySelectorAll('[data-lexical-node]').forEach(el => {
                console.log('Found node with key:', el.getAttribute('data-lexical-key'));
              });
            }
          } catch (e) {
            console.error('Error in highlight effect:', e);
          }
        });
      }, 10);
      
      // Remove highlight class after animation completes
      const removeClassTimer = setTimeout(() => {
        console.log('Removing highlights');
        highlightedNodes.forEach(nodeKey => {
          try {
            const element = editor.getElementByKey(nodeKey);
            if (element) {
              // Remove inline style
              element.style.backgroundColor = '';
              // Remove class
              element.classList.remove('highlight-added');
            }
          } catch (e) {
            console.error('Error removing highlight:', e);
          }
        });
        
        // Clear the highlighted nodes
        setHighlightedNodes([]);
      }, 1600); // Slightly longer than animation
      
      return () => {
        clearTimeout(addClassTimer);
        clearTimeout(removeClassTimer);
      };
    }, [editor, highlightedNodes]);
    
    // Register command to highlight nodes
    useEffect(() => {
      if (!editor) return;
      
      console.log('Registering highlight command');
      
      // Use a string constant for the command
      const HIGHLIGHT_COMMAND = 'highlight-nodes';
      
      return editor.registerCommand(
        HIGHLIGHT_COMMAND,
        (nodesToHighlight) => {
          console.log('Highlight command received:', nodesToHighlight);
          if (Array.isArray(nodesToHighlight) && nodesToHighlight.length > 0) {
            setHighlightedNodes(nodesToHighlight);
            return true;
          }
          return false;
        },
        1 // Priority
      );
    }, [editor]);
    
    return null;
  }

  const handleReviseSelection = async (selectedText, instruction, isInsertMode, cursorOffset) => {
    const editor = editorInstanceRef.current;
    if (!editor) {
      console.error('Editor reference is undefined');
      return;
    }
    
    // Capture the current editor state so we can restore it later
    const currentState = editor.getEditorState();
    const savedState = currentState.clone();
    
    trackTextRevision()

    // Get the current section content for the API call
    let sectionContent = '';
    currentState.read(() => {
      const root = $getRoot();
      sectionContent = root.getTextContent();
    });
    
    try {
      // Call the API to get the revised text
      // Pass cursorOffset as cursor_position to the API
      const result = await reviseText(
        selectedText,
        instruction,
        isInsertMode,
        sectionType || 'unknown',
        researchIdea || '',
        sectionContent,
        cursorOffset // Pass the cursor position to the API
      );
      
      if (!result.success || !result.revised_text) {
        console.error('API returned error or no revised text');
        return;
      }
      
      // Get the revised text from the API
      const revisedText = result.revised_text;
      console.log('Received revised text:', revisedText);
      
      // Restore the editor state to ensure selection is still valid
      editor.setEditorState(savedState);
      
      // Now update the editor with the revised text
      let updatedNodeKey = null;
      
      editor.update(() => {
        const selection = $getSelection();
        
        if (!$isRangeSelection(selection)) {
          console.error('No valid range selection found');
          return;
        }
        
        if (isInsertMode) {
          // Insert mode: Add text at cursor position
          selection.insertText(revisedText);
          
          // Store the node key for highlighting
          updatedNodeKey = selection.anchor.getNode().__key;
        } else {
          // Replace mode: Replace selected text
          selection.insertText(revisedText);
          
          // Store the node key for highlighting
          updatedNodeKey = selection.anchor.getNode().__key;
        }
      });
      
      // After the update, highlight the node
      if (updatedNodeKey) {
        highlightNodes(editor, [updatedNodeKey]);
      }
    } catch (error) {
      console.error('Error revising text:', error);
    }
  };

  const highlightNodes = (editor, nodeKeys) => {
    for (const nodeKey of nodeKeys) {
      setTimeout(() => {
        const element = editor.getElementByKey(nodeKey);
        if (element) {
          element.classList.add('highlight-added');
          
          setTimeout(() => {
            element.classList.remove('highlight-added');
          }, 1500);
        }
      }, 0);
    }
  };

  return (
    <EditorContext.Provider value={{ editorState, setEditorState }}>
      <LexicalComposer initialConfig={initialConfig} key={editorKey}>
        <div 
          className={`editor-container ${readOnly ? 'editor-readonly' : 'editor-editable'}`}
          style={styles.editor} 
          ref={editorRef}
        >
          {/* Add the ToolbarPlugin but conditionally render based on readOnly */}
          {!readOnly && (
            <div className="toolbar-container">
              <ToolbarPlugin />
            </div>
          )}
          
          <RichTextPlugin
            contentEditable={
              <ContentEditable style={styles.contentEditable} />
            }
            placeholder={<Placeholder 
              style={getPlaceholderStyle(readOnly)} 
              placeholder={placeholder} 
              readOnly={readOnly}
            />}
          />
          <HistoryPlugin />
          <OnChangePlugin onChange={handleEditorChange} />
          <CaptureEditorPlugin />
          <HighlightPlugin />
          {allowTextRevise && onReviseSelection && (
            <SelectionPopupPlugin 
              onReviseSelection={handleReviseSelection} 
              buttonText={reviseButtonText}
              placeholder={revisionPlaceholder}
              position={popupPosition}
            />
          )}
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