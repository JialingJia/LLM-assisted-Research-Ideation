import React from 'react';
import {
  Select,
  Option,
  Typography,
  Box
} from '@mui/joy';
import { VARIANTS } from './variants';
import { updateVariant } from './analytics';

const VariantSelector = ({ currentVariant, onChange }) => {
  // Handle variant change with tracking
  const handleVariantChange = (e, newValue) => {
    // Update the variant in analytics
    updateVariant(newValue);
    
    // Call the original onChange handler
    onChange(newValue);
  };

  return (
    <Box sx={{ display: 'flex', alignItems: 'center' }}>
      <Typography level="body-sm" sx={{ mr: 1 }}>Version:</Typography>
      <Select
        size="sm"
        value={currentVariant}
        onChange={handleVariantChange}
        sx={{ minWidth: 150 }}
      >
        <Option value={VARIANTS.FULL}>Sunflower</Option>
        <Option value={VARIANTS.MEDIUM_CONTROL}>Rose</Option>
        <Option value={VARIANTS.MINIMUM_CONTROL}>Daisy</Option>
      </Select>
    </Box>
  );
};

export default VariantSelector;