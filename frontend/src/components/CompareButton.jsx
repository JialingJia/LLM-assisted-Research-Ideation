// In CompareButton.jsx
import React from 'react';
import { Button, Tooltip } from '@mui/joy';
import HistoryIcon from '@mui/icons-material/History';

const CompareButton = ({ 
  visible = true,
  onClick, 
  section,
  disabled = false,
  hasPreviousVersion = false
}) => {
  if (!visible) return null;

  return (
    <Button
      size="sm"
      variant="outlined"
      color="neutral"
      onClick={() => onClick && onClick(section)}
      disabled={disabled}
      startDecorator={<HistoryIcon fontSize="small" />}
    >
      Revert
    </Button>
  );
};

export default CompareButton;