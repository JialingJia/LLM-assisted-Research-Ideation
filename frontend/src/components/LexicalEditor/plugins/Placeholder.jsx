import React, { useContext } from 'react';
import { EditorContext } from '../LexicalEditorComponent';

/**
 * Enhanced Placeholder component that adjusts its position based on 
 * whether the editor is in read-only mode (no toolbar) or editable mode (with toolbar).
 */
const Placeholder = ({ 
  style, 
  placeholder,
  readOnly = false
}) => {
  const { editorState } = useContext(EditorContext);
  const { isFocused } = editorState;
  
  // Combine base styles with position adjustments
  const combinedStyles = {
    ...style,
    // Adjust positioning dynamically based on readOnly prop
    ...(readOnly ? { top: '12px' } : { /* Keep the default top value from styles */ }),
    // Hide placeholder when editor is focused or has content
    opacity: isFocused ? 0 : 1,
    // Smooth transition for better UX
    transition: 'opacity 0.15s ease',
  };
  
  return (
    <div style={combinedStyles} className={`editor-placeholder ${readOnly ? 'readonly' : ''}`}>
      {placeholder}
    </div>
  );
};

export default Placeholder;