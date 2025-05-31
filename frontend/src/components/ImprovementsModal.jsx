import React from 'react';
import {
  Typography,
  Box,
  Button,
  Divider,
  IconButton,
  CircularProgress,
  List,
  ListItem,
  ListItemContent,
  Checkbox,
  Textarea,
  FormLabel,
  FormControl,
  Modal,
  ModalDialog,
  ModalClose,
  Alert
} from '@mui/joy';
import DeleteIcon from '@mui/icons-material/Delete';
import AddCircleOutlineIcon from '@mui/icons-material/AddCircleOutline';
import RefreshIcon from '@mui/icons-material/Refresh';
import Tooltip from '@mui/joy/Tooltip';
import { trackImprovementsSelected, trackTotalImprovementsSelected, trackCustomImprovement } from './analytics';

const ImprovementsModal = ({
  open,
  onClose,
  isLoading,
  isRefining,
  error,
  allAvailableImprovements,
  selectedImprovements,
  customImprovement,
  customImprovements,
  setCustomImprovement,
  generateNewIdea,
  setGenerateNewIdea,
  handleAddCustomImprovement,
  handleDeleteCustomImprovement,
  handleImprovementToggle,
  handleCustomImprovementToggle,
  handleConfirmImprovements,
  allowCustomImprovements,
  allowSuggestedImprovements,
  autoSelectAllImprovements,
  lastEvaluationTimestamp,
  isUsingCachedResults,
  onRefreshEvaluation
}) => {
  // Helper to get selected improvements count
  const getSelectedCount = () => {
    const llmCount = selectedImprovements.length;
    const customCount = customImprovements.filter(imp => imp.selected).length;
    return llmCount + customCount;
  };

  const formatTimeAgo = (timestamp) => {
    if (!timestamp) return '';
    
    const now = new Date();
    const diff = Math.floor((now - timestamp) / 1000); // seconds ago
    
    if (diff < 60) return `${diff} seconds ago`;
    if (diff < 3600) return `${Math.floor(diff/60)} minutes ago`;
    if (diff < 86400) return `${Math.floor(diff/3600)} hours ago`;
    return `${Math.floor(diff/86400)} days ago`;
  };

  // Create a wrapper for the handleConfirmImprovements function with trackers
  const handleConfirmWithTracking = () => {
    // Track the action
    trackImprovementsSelected();
    
    // Calculate the total number of selected improvements
    let totalSelected;
    
    if (autoSelectAllImprovements) {
      // In auto-select mode, all improvements are selected
      totalSelected = allAvailableImprovements.length + 
        customImprovements.filter(imp => imp.selected).length;
    } else {
      // In manual select mode, only count explicitly selected improvements
      totalSelected = selectedImprovements.length + 
        customImprovements.filter(imp => imp.selected).length;
    }
    
    // Track the count of improvements
    trackTotalImprovementsSelected(totalSelected);
    
    // Call the original function
    handleConfirmImprovements();
  };

  return (
    <Modal open={open} onClose={onClose}>
      <ModalDialog
        aria-labelledby="improvements-modal-title"
        size="md"
        variant="soft"
        sx={{ maxWidth: '600px' }}
      >
        <ModalClose />
        <Box sx={{ 
            display: 'flex', 
            alignItems: 'center',
            mb: 0,
            flexWrap: 'nowrap'
          }}>
          <Typography id="improvements-modal-title" level="h5" sx={{mr:1}}>
            {autoSelectAllImprovements 
              ? "Research Refinement" 
              : "Select Improvements for Research Refinement"}
          </Typography>

          {/* Add refresh button */}
          {onRefreshEvaluation && (
            <Tooltip title="re-run evaluation">
              <IconButton
                onClick={onRefreshEvaluation}
                disabled={isLoading || isRefining}
                variant="plain"
                color='primary'
              >
              <RefreshIcon/>
            </IconButton>
            </Tooltip>
          )}
        </Box>

        <Typography level="body-sm" sx={{ mb: 2 }}>
          <span style={{ color: 'var(--joy-palette-text-secondary)' }}>
            {autoSelectAllImprovements
              ? "The system will automatically apply all suggested improvements." 
              : "Choose specific improvements to incorporate in the refined research."}
          </span>
          
          {isUsingCachedResults && lastEvaluationTimestamp && (
            <>
              {" "}
              <span style={{ 
                color: 'var(--joy-palette-text-tertiary)', 
                fontStyle: 'italic'
              }}>
                (Using evaluation from {formatTimeAgo(lastEvaluationTimestamp)})
              </span>
            </>
          )}
        </Typography>
        
        {/* Refine error message if any */}
        {error && (
          <Box sx={{ 
            mb: 2, 
            p: 1, 
            bgcolor: 'danger.50', 
            color: 'danger.600',
            borderRadius: 'sm',
            fontSize: 'sm' 
          }}>
            {error}
          </Box>
        )}
        
        {/* LLM-suggested improvements section */}
        {allowSuggestedImprovements && (
          <Box sx={{ mb: 1 }}>
            <Typography level="title-sm" sx={{ mb: 1 }}>
              {autoSelectAllImprovements ? "Suggested Improvements" : "LLM-Suggested Improvements"}
            </Typography>
            {isLoading && (
              <Box sx={{ 
                display: 'flex', 
                alignItems: 'center', 
                justifyContent: 'center',
                p: 4 
              }}>
                <CircularProgress />
              </Box>
            )}
            {!isLoading && allAvailableImprovements.length > 0 && (
              <List 
                sx={{ 
                  bgcolor: 'background.surface',
                  borderRadius: 'md',
                  p: 1,
                  maxHeight: '300px',
                  overflow: 'auto'
                }}
              >
                {allAvailableImprovements.map((improvement) => (
                  <ListItem key={improvement.id}>
                    {!autoSelectAllImprovements && (
                      <Checkbox
                        checked={selectedImprovements.includes(improvement.id)}
                        onChange={() => handleImprovementToggle(improvement.id)}
                        sx={{ mr: 1 }}
                      />
                    )}
                    <ListItemContent>
                      <Typography level="body-sm">
                        {improvement.text}
                      </Typography>
                      <Typography level="body-xs" color="primary">
                        Criteria: {improvement.criteriaName}
                      </Typography>
                    </ListItemContent>
                  </ListItem>
                ))}
              </List>
            )}
            {!isLoading && allAvailableImprovements.length === 0 && (
              <Box sx={{ 
                p: 2, 
                bgcolor: 'background.surface',
                borderRadius: 'md',
                color: 'text.secondary' 
              }}>
                <Typography level="body-sm" textAlign="center">
                  No improvement suggestions available. Try providing feedback on reflections first.
                </Typography>
              </Box>
            )}
          </Box>
        )}
        
        {/* Custom improvements section */}
        {allowCustomImprovements && (
          <Box sx={{ mb: 0 }}>
            <Typography level="title-sm" sx={{ mb: 1 }}>
              Custom Improvements
            </Typography>
            
            {/* Add custom improvement input */}
            <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
              <FormControl sx={{ flexGrow: 1 }}>
                <Textarea
                  placeholder="Enter your own improvement suggestion..."
                  minRows={1}
                  value={customImprovement}
                  onChange={(e) => setCustomImprovement(e.target.value)}
                />
              </FormControl>
              <Button
                variant="solid"
                color="primary"
                onClick={handleAddCustomImprovement}
                disabled={!customImprovement.trim()}
                sx={{ alignSelf: 'flex-end' }}
              >
                <AddCircleOutlineIcon />
              </Button>
            </Box>
            
            {/* List of added custom improvements */}
            {customImprovements.length > 0 && (
              <List 
                sx={{ 
                  bgcolor: 'background.surface',
                  borderRadius: 'md',
                  p: 1
                }}
              >
                {customImprovements.map((improvement) => (
                  <ListItem key={improvement.id}>
                    <Checkbox
                      checked={improvement.selected}
                      onChange={() => handleCustomImprovementToggle(improvement.id)}
                      sx={{ mr: 1 }}
                    />
                    <ListItemContent>
                      <Typography level="body-sm">
                        {improvement.text}
                      </Typography>
                    </ListItemContent>
                    <IconButton
                      size="sm"
                      color="danger"
                      variant="plain"
                      onClick={() => handleDeleteCustomImprovement(improvement.id)}
                    >
                      <DeleteIcon fontSize="small" />
                    </IconButton>
                  </ListItem>
                ))}
              </List>
            )}
          </Box>
        )}

        {/* Whether to generate a complete new idea */}
        <Box sx={{ mb: 0 }}>
          <FormControl>
            <FormLabel id="generate-new-idea-label">Renaming the research idea?</FormLabel>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Checkbox
                checked={generateNewIdea}
                onChange={(e) => setGenerateNewIdea(e.target.checked)}
                id="generate-new-idea"
              />
              <Typography level="body-sm">
                If selected, the system will generate a new research idea name based on your selected improvements. If not selected, the system will retain the previous idea name, only revising the corresponding content.
              </Typography>
            </Box>
          </FormControl>
        </Box>
        
        <Divider sx={{ my: 2 }} />
        
        {/* Confirmation buttons */}
        <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
          {/* Cancel button - don't show for minimal version */}
          {!autoSelectAllImprovements && (
            <Button
              variant="outlined"
              color="neutral"
              onClick={onClose}
            >
              Cancel
            </Button>
          )}
          <Button
            variant="solid"
            color="primary"
            onClick={handleConfirmWithTracking}
            disabled={
              // For auto-select, only disable during loading/refining
              // For manual selection, check if any are selected
              (autoSelectAllImprovements
                ? (isRefining || isLoading)
                : (getSelectedCount() === 0 || isRefining || isLoading))
            }
            startDecorator={isRefining ? <CircularProgress size="sm" /> : null}
          >
            {isRefining ? 'Refining...' : (
              autoSelectAllImprovements
                ? 'Apply All Improvements' 
                : 'Apply Selected Improvements'
            )}
          </Button>
        </Box>
      </ModalDialog>
    </Modal>
  );
};

export default ImprovementsModal;