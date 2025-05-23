// LexicalEditor/plugins/Placeholder.jsx
import React, { useState, useEffect } from 'react';
import { LexicalComposerContext } from '@lexical/react/LexicalComposerContext';
import { $getRoot } from 'lexical';
import { styles } from '../styles';

// Memoized placeholder component for better performance
const Placeholder = React.memo(function Placeholder({ placeholder }) {
  const [editor] = React.useContext(LexicalComposerContext);
  const [isEditorEmpty, setIsEditorEmpty] = useState(true);

  useEffect(() => {
    return editor.registerUpdateListener(({ editorState }) => {
      editorState.read(() => {
        const root = $getRoot();
        const isEmpty = root.getTextContent().trim().length === 0;
        setIsEditorEmpty(isEmpty);
      });
    });
  }, [editor]);

  if (!isEditorEmpty) {
    return null;
  }

  return (
    <div className="editor-placeholder" style={styles.placeholder}>
      {placeholder}
    </div>
  );
});

export default Placeholder;