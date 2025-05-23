import React from 'react';
import { IconButton, Tooltip } from '@mui/joy';
import CompareArrowsIcon from '@mui/icons-material/CompareArrows';

const CompareButton = ({ 
  visible = true, // Default to always visible
  onClick, 
  section,
  disabled = false,
  hasPreviousVersion = false // Keep for potential future use, but don't disable based on this
}) => {
  // Always show button when visible is true
  if (!visible) return null;

  return (
    <Tooltip title={`Compare ${section} with previous version`} placement="top">
      <IconButton
        size="sm"
        variant="plain"
        color="primary"
        onClick={() => onClick && onClick(section)}
        disabled={disabled} // Only disable based on the disabled prop, not hasPreviousVersion
        sx={{ 
          ml: 1,
          opacity: 0.7,
          '&:hover': {
            opacity: 1,
            bgcolor: 'primary.50'
          }
        }}
      >
        <CompareArrowsIcon fontSize="small" />
      </IconButton>
    </Tooltip>
  );
};

export default CompareButton;