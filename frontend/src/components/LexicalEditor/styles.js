// LexicalEditor/styles.js

// ==========================================================
// Theme constants - streamlined for better maintainability
// ==========================================================
const THEME = {
  colors: {
    // Core colors
    primary: '#3b82f6',
    border: '#e5e7eb',
    text: {
      primary: '#111827',
      secondary: '#6b7280',
      placeholder: '#9ca3af',
    },
    background: {
      paper: '#ffffff',
      popup: 'rgba(255, 255, 255, 0.98)',
    },
    
    focus: {
      border: '#3b82f6',
      shadow: 'rgba(59, 130, 246, 0.2)',
    },
    hover: {
      primary: '#2563eb',
    },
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
      md: '15px',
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
    minHeight: '150px',
    border: `1px solid ${THEME.colors.border}`,
    borderRadius: THEME.borderRadius.sm,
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
    padding: THEME.spacing.md,
    outline: 'none',
    fontSize: THEME.fonts.size.md,
    lineHeight: 1.5,
    fontFamily: 'inherit',
    overflow: 'auto',
    textAlign: 'left',
    alignSelf: 'stretch',
    width: '97%',
    height: '100%',
    
    [MEDIA_QUERIES.mobile]: {
      padding: THEME.spacing.sm,
      fontSize: THEME.fonts.size.xs,
    },
  },
  
  placeholder: {
    color: THEME.colors.text.placeholder,
    position: 'absolute',
    top: THEME.spacing.md,
    left: THEME.spacing.md,
    pointerEvents: 'none',
    fontSize: THEME.fonts.size.md,
    lineHeight: '1.5',
    fontFamily: 'inherit',
    padding: 0,
    
    [MEDIA_QUERIES.mobile]: {
      top: THEME.spacing.sm,
      left: THEME.spacing.sm,
      fontSize: THEME.fonts.size.xs,
    },
  },
};

// Selection popup styles
const popupStyles = {
  // Popup container
  selectionPopup: {
    position: 'fixed',
    zIndex: THEME.zIndex + 100, // Increase z-index to ensure it appears on top
    backgroundColor: THEME.colors.background.popup,
    borderRadius: THEME.borderRadius.lg,
    boxShadow: THEME.shadows.popup,
    padding: '10px 12px',
    backdropFilter: 'blur(8px)',
    border: `1px solid ${THEME.colors.border}`,
    animation: 'fadeIn 0.2s ease-out',
    transform: 'none',
    top: 0, // These will be overridden by the positioning logic
    left: 0, // These will be overridden by the positioning logic
    margin: 0,
    maxWidth: '320px',
    width: 'auto',
    display: 'inline-block',
    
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
    border: `1px solid rgba(229, 231, 235, 0.8)`,
    fontSize: THEME.fonts.size.sm,
    lineHeight: 1.4,
    transition: THEME.transition,
    backgroundColor: 'rgba(255, 255, 255, 0.7)',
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
};

export default styles;