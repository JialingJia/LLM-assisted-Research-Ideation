// LexicalEditor/styles.js

// ==========================================================
// Theme constants - streamlined for better maintainability
// ==========================================================
const THEME = {
  colors: {
    // Core colors
    primary: '#3b82f6',
    border: 'var(--joy-palette-divider)',
    text: {
      primary: 'var(--joy-palette-text-primary)',
      secondary: 'var(--joy-palette-text-secondary)',
      placeholder: 'var(--joy-palette-text-tertiary)',
    },
    background: {
      paper: 'var(--joy-palette-background-surface)',
      popup: 'var(--joy-palette-background-popup)',
      toolbar: 'var(--joy-palette-background-level1)',
    },
    
    focus: {
      border: '#3b82f6',
      shadow: 'rgba(59, 130, 246, 0.2)',
    },
    hover: {
      primary: '#2563eb',
      toolbar: 'var(--joy-palette-background-level2)',
    },
    
    // New toolbar-specific colors
    toolbar: {
      icon: 'var(--joy-palette-text-secondary)', // Slightly translucent for inactive
      iconActive: 'var(--joy-palette-text-primary)',         // Solid for active
      iconDisabled: 'var(--joy-palette-neutral-plainDisabledColor)', // More translucent for disabled
      // divider: '#e5e7eb',
    }
  },
  
  spacing: {
    xs: '4px',
    sm: '8px',
    md: '12px',
    lg: '16px',
  },
  
  borderRadius: {
    sm: '4px',
    md: '6px',
    lg: '8px',
  },
  
  fonts: {
    size: {
      xs: '12px',
      sm: '13px',
      md: '16px',
    },
    weight: {
      normal: 400,
      medium: 500,
      semibold: 600,
    },
  },
  
  shadows: {
    sm: '0 1px 2px rgba(0, 0, 0, 0.05)',
    md: '0 4px 6px rgba(0, 0, 0, 0.05), 0 2px 4px rgba(0, 0, 0, 0.05)',
    popup: '0 4px 20px rgba(0, 0, 0, 0.08), 0 1px 3px rgba(0, 0, 0, 0.05)',
  },
  
  transition: 'all 0.2s ease',
  zIndex: 1300,
};

// ==========================================================
// Keyframes for animations
// ==========================================================
const keyframes = {
  fadeIn: `
    @keyframes fadeIn {
      from { 
        opacity: 0; 
        transform: translateY(-6px) scale(0.98); 
      }
      to { 
        opacity: 1; 
        transform: translateY(0) scale(1); 
      }
    }
  `,
  fadeOut: `
    @keyframes fadeOut {
      from { 
        opacity: 1; 
        transform: translateY(0) scale(1); 
      }
      to { 
        opacity: 0; 
        transform: translateY(-6px) scale(0.98); 
      }
    }
  `,
};

// ==========================================================
// Media Queries
// ==========================================================
const MEDIA_QUERIES = {
  mobile: '@media (maxWidth: 600px)',
};

// ==========================================================
// Style definitions
// ==========================================================

// Editor container and content styles
const editorStyles = {
  '.lexical-paragraph': {
    marginTop: 0,
    marginBottom: 10,
  },

  editor: {
    position: 'relative',
    width: '100%',
    height: '100%',
    minHeight: '220px',
    display: 'flex',
    flexDirection: 'column',
    transition: THEME.transition,
    overflow: 'hidden', // Add this to ensure proper overflow handling
    
    '&:focusWithin': {
      borderColor: THEME.colors.focus.border,
      boxShadow: `0 0 0 2px ${THEME.colors.focus.shadow}`,
    },
    
    [MEDIA_QUERIES.mobile]: {
      minHeight: '120px',
    },
  },
  
  contentEditable: {
    flex: 1,
    padding: `${THEME.spacing.xs} ${THEME.spacing.lg} ${THEME.spacing.md}`,
    outline: 'none',
    fontSize: THEME.fonts.size.md,
    lineHeight: 1.65,
    fontFamily: 'inherit',
    overflow: 'auto',
    textAlign: 'left',
    alignSelf: 'stretch',
    boxSizing: 'border-box',
    width: '100%',
    height: '100%',
    
    [MEDIA_QUERIES.mobile]: {
      padding: THEME.spacing.sm,
      fontSize: THEME.fonts.size.xs,
    },
  },
}
  
// Function to dynamically get placeholder styles based on readOnly prop
export const getPlaceholderStyle = (readOnly = false) => {
  // Base placeholder styles
  const baseStyles = {
    color: THEME.colors.text.placeholder,
    position: 'absolute',
    pointerEvents: 'none',
    fontSize: THEME.fonts.size.md,
    lineHeight: '1.5',
    fontFamily: 'inherit',
    padding: 0,
  };
  
  // Apply different top positions based on readOnly
  if (readOnly) {
    // No toolbar, so place at the top
    return {
      ...baseStyles,
      top: THEME.spacing.md,
      left: THEME.spacing.lg,
      
      [MEDIA_QUERIES.mobile]: {
        top: THEME.spacing.sm,
        left: THEME.spacing.sm,
        fontSize: THEME.fonts.size.xs,
      },
    };
  } else {
    // With toolbar, position below it
    return {
      ...baseStyles,
      top: '38px', // Toolbar height + padding
      left: THEME.spacing.lg,
      
      [MEDIA_QUERIES.mobile]: {
        top: 'calc(42px + 8px)', // Smaller toolbar on mobile
        left: THEME.spacing.sm,
        fontSize: THEME.fonts.size.xs,
      },
    };
  }
};

// Selection popup styles
const popupStyles = {
  // Popup container
  selectionPopup: {
    // position: 'fixed',
    zIndex: THEME.zIndex, // Increase z-index to ensure it appears on top
    backgroundColor: THEME.colors.background.popup,
    borderRadius: THEME.borderRadius.lg,
    boxShadow: THEME.shadows.popup,
    padding: '10px 12px',
    backdropFilter: 'blur(8px)',
    border: `1px solid ${THEME.colors.border}`,
    animation: 'fadeIn 0.2s ease-out',
    transform: 'none',
    // top: 0, // These will be overridden by the positioning logic
    // left: 0, // These will be overridden by the positioning logic
    // margin: 0,
    // maxWidth: '320px',
    // width: 'auto',
    // display: 'inline-block',
    
    [MEDIA_QUERIES.mobile]: {
      padding: '8px 10px',
      maxWidth: '280px',
    },
  },
  
  // Arrow pointing to selected text
  popupArrow: {
    position: 'absolute', // This stays as absolute since it's relative to the popup
    width: '10px',
    height: '10px',
    backgroundColor: THEME.colors.background.popup,
    border: `1px ${THEME.colors.border}`,
    borderRight: 'none',
    borderBottom: 'none',
    transform: 'rotate(45deg)',
    zIndex: -1,
  },
  
  // Container for input and button
  inputContainer: {
    display: 'flex',
    alignItems: 'center',
    gap: THEME.spacing.sm,
    width: '100%',
  },
  
  // Input field
  popupInput: {
    flex: 1,
    padding: '6px 10px',
    borderRadius: THEME.borderRadius.md,
    border: `1px solid ${THEME.colors.border}`,
    fontSize: THEME.fonts.size.sm,
    lineHeight: 1.4,
    transition: THEME.transition,
    backgroundColor: THEME.colors.background.paper,
    outline: 'none',
    minWidth: '200px',
    color: THEME.colors.text.primary,
    
    '&:focus': {
      borderColor: THEME.colors.primary,
      boxShadow: `0 0 0 2px ${THEME.colors.focus.shadow}`,
    },
    
    '&::placeholder': {
      color: THEME.colors.text.placeholder,
    },
    
    [MEDIA_QUERIES.mobile]: {
      padding: '5px 8px',
      fontSize: THEME.fonts.size.xs,
    },
  },
  
  // Button style
  reviseButton: {
    backgroundColor: THEME.colors.primary,
    color: 'white',
    borderRadius: THEME.borderRadius.md,
    padding: '6px 10px',
    fontSize: THEME.fonts.size.sm,
    fontWeight: THEME.fonts.weight.medium,
    minWidth: 'auto',
    whiteSpace: 'nowrap',
    transition: THEME.transition,
    border: 'none',
    cursor: 'pointer',
    boxShadow: THEME.shadows.sm,
    
    '&:hover': {
      backgroundColor: THEME.colors.hover.primary,
      transform: 'translateY(-1px)',
      boxShadow: THEME.shadows.md,
    },
    
    '&:active': {
      transform: 'translateY(0)',
      boxShadow: THEME.shadows.sm,
    },
    
    [MEDIA_QUERIES.mobile]: {
      padding: '5px 8px',
      fontSize: THEME.fonts.size.xs,
    },
  },
};

// Toolbar styles
const toolbarStyles = {
  // Toolbar container
  toolbar: {
    display: 'flex',
    alignItems: 'center',
    padding: `8`,
    borderBottom: `1px solid ${THEME.colors.border}`,
    backgroundColor: THEME.colors.background.toolbar,
    flexWrap: 'wrap',
    gap: THEME.spacing.xs,
    
    [MEDIA_QUERIES.mobile]: {
      padding: `8`,
    },
  },
  
  // Toolbar item (button)
  '.toolbar-item': {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    padding: THEME.spacing.sm,
    borderRadius: THEME.borderRadius.sm,
    border: 'none',
    background: 'none',
    cursor: 'pointer',
    transition: THEME.transition,
    
    '&:hover:not([disabled])': {
      backgroundColor: THEME.colors.hover.toolbar,
    },
    
    '&.active': {
      backgroundColor: THEME.colors.hover.toolbar,
    },
    
    '&.spaced': {
      marginRight: THEME.spacing.xs,
    },
    
    '&:disabled': {
      cursor: 'not-allowed',
    },
    
    [MEDIA_QUERIES.mobile]: {
      padding: THEME.spacing.xs,
    },
  },
  
  // Format icons in toolbar
  '.toolbar-item i.format': {
    backgroundSize: 'contain',
    backgroundPosition: 'center',
    backgroundRepeat: 'no-repeat',
    display: 'flex',
    height: '18px',
    width: '18px',
    opacity: 0.6,
    transition: THEME.transition,
    
    [MEDIA_QUERIES.mobile]: {
      height: '16px',
      width: '16px',
    },
  },
  
  '.toolbar-item:disabled i.format': {
    opacity: 0.2,
  },
  
  '.toolbar-item.active i.format': {
    opacity: 1,
  },
  
  '.toolbar-item:hover:not([disabled]) i.format': {
    opacity: 0.8,
  },
  
  // Divider in toolbar
  
  // Format icon styles
  '.format.bold': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M8 11h4.5a2.5 2.5 0 1 0 0-5H8v5zm10 4.5a4.5 4.5 0 0 1-4.5 4.5H6V4h6.5a4.5 4.5 0 0 1 3.256 7.606A4.498 4.498 0 0 1 18 15.5zM8 13v5h5.5a2.5 2.5 0 1 0 0-5H8z"/></svg>')`,
  },
  
  '.format.italic': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M15 20H7v-2h2.927l2.116-12H9V4h8v2h-2.927l-2.116 12H15z"/></svg>')`,
  },
  
  '.format.underline': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M8 3v9a4 4 0 1 0 8 0V3h2v9a6 6 0 1 1-12 0V3h2zM4 20h16v2H4v-2z"/></svg>')`,
  },
  
  '.format.strikethrough': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M17.154 14c.23.516.346 1.09.346 1.72 0 1.342-.524 2.392-1.571 3.147C14.88 19.622 13.433 20 11.586 20c-1.64 0-3.263-.381-4.87-1.144V16.6c1.52.877 3.075 1.316 4.666 1.316 2.551 0 3.83-.732 3.839-2.197a2.21 2.21 0 0 0-.648-1.603l-.12-.117H3v-2h18v2h-3.846zm-4.078-3H7.629a4.086 4.086 0 0 1-.481-.522C6.716 9.92 6.5 9.246 6.5 8.452c0-1.236.466-2.287 1.397-3.153C8.83 4.433 10.271 4 12.222 4c1.471 0 2.879.328 4.222.984v2.152c-1.2-.687-2.515-1.03-3.946-1.03-2.48 0-3.719.782-3.719 2.346 0 .42.218.786.654 1.099.436.313.974.562 1.613.75.62.18 1.297.414 2.03.699z"/></svg>')`,
  },
  
  '.format.left-align': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M3 4h18v2H3V4zm0 15h14v2H3v-2zm0-5h18v2H3v-2zm0-5h14v2H3V9z"/></svg>')`,
  },
  
  '.format.center-align': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M3 4h18v2H3V4zm2 15h14v2H5v-2zm-2-5h18v2H3v-2zm2-5h14v2H5V9z"/></svg>')`,
  },
  
  '.format.right-align': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M3 4h18v2H3V4zm4 15h14v2H7v-2zm-4-5h18v2H3v-2zm4-5h14v2H7V9z"/></svg>')`,
  },
  
  '.format.justify-align': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M3 4h18v2H3V4zm0 15h18v2H3v-2zm0-5h18v2H3v-2zm0-5h18v2H3V9z"/></svg>')`,
  },
  
  '.format.undo': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M5.828 7l2.536 2.536L6.95 10.95 2 6l4.95-4.95 1.414 1.414L5.828 5H13a8 8 0 1 1 0 16H4v-2h9a6 6 0 1 0 0-12H5.828z"/></svg>')`,
  },
  
  '.format.redo': {
    backgroundImage: `url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path fill="none" d="M0 0h24v24H0z"/><path d="M18.172 7H11a6 6 0 1 0 0 12h9v2h-9a8 8 0 1 1 0-16h7.172l-2.536-2.536L17.05 1.05 22 6l-4.95 4.95-1.414-1.414L18.172 7z"/></svg>')`,
  },
};

// ==========================================================
// Export styles
// ==========================================================
export const styles = {
  // Global styles for keyframes
  '@global': {
    ...keyframes,
  },
  
  // Editor styles
  ...editorStyles,
  
  // Selection popup styles
  ...popupStyles,
  
  // Toolbar styles
  ...toolbarStyles,
};

export default styles;