import React, { useState } from 'react';
import {
  Modal,
  ModalDialog,
  ModalClose,
  Typography,
  Box,
  Button,
  Divider,
  Stack,
  Alert,
  Card,
  CardContent,
  Checkbox
} from '@mui/joy';

// Import ExpandableMessage from EvaluationDrawer
const ExpandableMessage = ({ message, type = "content", maxLength = 200 }) => {
  const [expanded, setExpanded] = useState(false);
  
  // Calculate if the message is likely to be longer than maxLength
  const isLongMessage = message && message.length > maxLength;
  
  // Get the preview text
  const previewText = isLongMessage && !expanded ? `${message.substring(0, maxLength)}...` : message;
  
  // Get the color scheme based on message type
  const colorScheme = type === "previous" ? "neutral" : "primary";
  
  return (
    <Card 
      variant="soft" 
      color={colorScheme}
      sx={{ 
        cursor: isLongMessage ? 'pointer' : 'default',
        transition: 'all 0.2s ease',
        '&:hover': isLongMessage ? { 
          boxShadow: 'sm',
          borderColor: `${colorScheme}.400`
        } : {},
        minHeight: '20px',
        display: 'flex',
        flexDirection: 'column'
      }}
      onClick={() => isLongMessage && setExpanded(!expanded)}
    >
      <CardContent sx={{ 
        p: 0, 
        position: 'relative',
        flex: 1,
        display: 'flex',
        flexDirection: 'column'
      }}>
        <Typography 
          level="body-sm" 
          sx={{ 
            whiteSpace: 'pre-wrap',
            wordBreak: 'break-word',
            flex: 1
          }}
        >
          {previewText || (
            <span style={{ fontStyle: 'italic', color: 'var(--joy-palette-text-tertiary)' }}>
              {type === "previous" ? "None" : "No current content"}
            </span>
          )}
        </Typography>
        
        {isLongMessage && (
          <Typography 
            level="body-xs" 
            color={colorScheme}
            sx={{ 
              mt: 1,
              textAlign: 'center',
              cursor: 'pointer',
              '&:hover': { textDecoration: 'underline' }
            }}
            onClick={(e) => {
              e.stopPropagation();
              setExpanded(!expanded);
            }}
          >
            {expanded ? 'Show less' : 'Show more'}
          </Typography>
        )}
      </CardContent>
    </Card>
  );
};

const ComparisonModal = ({
  open,
  onClose,
  currentVersion = {},
  previousVersion = null,
  triggeredSection = null,
  onRevert
}) => {
  const [error, setError] = useState(null);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selectedSections, setSelectedSections] = useState([]);
  const [confirmationState, setConfirmationState] = useState(null); // null, 'selective', 'full'

  // Section configuration - use formatted versions for display
  const sections = [
    {
      id: 'idea',
      label: 'Research Idea',
      currentContent: currentVersion.researchIdea || '',
      previousContent: previousVersion?.formatted?.researchIdea || previousVersion?.researchIdea || '',
      selectable: false // Research idea changes = undo whole changes
    },
    {
      id: 'literature',
      label: 'Literature exploration and synthesis',
      currentContent: currentVersion.literatureSynthesis || '',
      previousContent: previousVersion?.formatted?.literatureSynthesis || previousVersion?.literatureSynthesis || '',
      selectable: true
    },
    {
      id: 'goals',
      label: 'Research goals',
      currentContent: currentVersion.researchGoals || '',
      previousContent: previousVersion?.formatted?.researchGoals || previousVersion?.researchGoals || '',
      selectable: true
    },
    {
      id: 'plan',
      label: 'Study plan',
      currentContent: currentVersion.studyPlan || '',
      previousContent: previousVersion?.formatted?.studyPlan || previousVersion?.studyPlan || '',
      selectable: true
    }
  ];

  // Filter sections that have content or changes
  const sectionsToShow = sections.filter(section => 
    section.currentContent || section.previousContent
  );

  // Check if we have any previous version data
  const hasPreviousVersion = !!previousVersion;
  
  // Check which sections have actual changes
  const sectionsWithChanges = sections.filter(section => 
    section.currentContent !== section.previousContent && 
    hasPreviousVersion
  );

  // Get selectable sections with changes
  const selectableSectionsWithChanges = sectionsWithChanges.filter(section => section.selectable);

  // Handle section selection toggle
  const handleSectionToggle = (sectionId) => {
    setSelectedSections(prev => 
      prev.includes(sectionId) 
        ? prev.filter(id => id !== sectionId)
        : [...prev, sectionId]
    );
  };

  // Handle enter selection mode
  const handleEnterSelectionMode = () => {
    setSelectionMode(true);
    setSelectedSections([]);
  };

  // Handle cancel selection
  const handleCancelSelection = () => {
    setSelectionMode(false);
    setSelectedSections([]);
    setConfirmationState(null);
  };

  // Handle confirm selective revert
  const handleConfirmSelectiveRevert = () => {
    if (selectedSections.length === 0) {
      setError('Please select at least one section to revert.');
      return;
    }
    setConfirmationState('selective');
  };

  // Handle confirm full revert
  const handleConfirmFullRevert = () => {
    setConfirmationState('full');
  };

  // Execute selective revert
  const executeSelectiveRevert = () => {
    if (onRevert && selectedSections.length > 0) {
      onRevert(selectedSections);
    }
    handleClose();
  };

  // Execute full revert
  const executeFullRevert = () => {
    const allSectionIds = sectionsWithChanges.map(section => section.id);
    if (onRevert && allSectionIds.length > 0) {
      onRevert(allSectionIds);
    }
    handleClose();
  };

  // Handle modal close
  const handleClose = () => {
    setError(null);
    setSelectionMode(false);
    setSelectedSections([]);
    setConfirmationState(null);
    onClose();
  };

  // Render individual section comparison
  const renderSectionComparison = (section) => {
    const hasChanges = hasPreviousVersion && (section.currentContent !== section.previousContent);
    
    // Always show sections that have current content or previous content
    if (!section.currentContent && !section.previousContent) {
      return null;
    }

    return (
      <Box key={section.id} sx={{ mb: 3 }}>
        {/* Section Header */}
        <Box sx={{ 
          display: 'flex', 
          justifyContent: 'space-between', 
          alignItems: 'center',
          mb: 2 
        }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            {/* Show checkbox only in selection mode and for selectable sections with changes */}
            {selectionMode && section.selectable && hasChanges && (
              <Checkbox
                checked={selectedSections.includes(section.id)}
                onChange={() => handleSectionToggle(section.id)}
                color="primary"
                size="lg"
                variant="solid"
              />
            )}
            <Typography level="title-sm" fontWeight="bold">
              {section.label}
            </Typography>
          </Box>
        </Box>

        {/* Side-by-side comparison using ExpandableMessage */}
        <Box sx={{ 
          display: 'grid', 
          gridTemplateColumns: '1fr 1fr', 
          gap: 2
        }}>
          {/* Previous Version */}
          <ExpandableMessage 
            message={section.previousContent}
            type="previous"
            maxLength={300}
          />

          {/* Current Version */}
          <ExpandableMessage 
            message={section.currentContent}
            type="current"
            maxLength={300}
          />
        </Box>
      </Box>
    );
  };

  // Render confirmation dialog content
  const renderConfirmationContent = () => {
    if (confirmationState === 'selective') {
      const selectedSectionLabels = sections
        .filter(section => selectedSections.includes(section.id))
        .map(section => section.label);

      return (
        <Box sx={{ p: 3, textAlign: 'center' }}>
          <Typography level="title-md" sx={{ mb: 2 }}>
            Confirm Section Revert
          </Typography>
          <Typography level="body-sm" sx={{ mb: 3 }}>
            Are you sure you want to revert the following sections to their previous versions?
          </Typography>
          <Box sx={{ mb: 3 }}>
            {selectedSectionLabels.map(label => (
              <Typography key={label} level="body-sm" sx={{ fontWeight: 'bold' }}>
                • {label}
              </Typography>
            ))}
          </Box>
          <Box sx={{ display: 'flex', gap: 2, justifyContent: 'center' }}>
            <Button
              variant="outlined"
              color="neutral"
              onClick={() => setConfirmationState(null)}
            >
              Cancel
            </Button>
            <Button
              variant="solid"
              color="warning"
              onClick={executeSelectiveRevert}
            >
              Revert Selected Sections
            </Button>
          </Box>
        </Box>
      );
    }

    if (confirmationState === 'full') {
      return (
        <Box sx={{ p: 3, textAlign: 'center' }}>
          <Typography level="title-md" sx={{ mb: 2 }}>
            Confirm Full Revert
          </Typography>
          <Typography level="body-sm" sx={{ mb: 3 }}>
            Are you sure you want to undo all changes and revert to the previous version? This action cannot be undone.
          </Typography>
          <Box sx={{ display: 'flex', gap: 2, justifyContent: 'center' }}>
            <Button
              variant="outlined"
              color="neutral"
              onClick={() => setConfirmationState(null)}
            >
              Cancel
            </Button>
            <Button
              variant="solid"
              color="danger"
              onClick={executeFullRevert}
            >
              Undo All Changes
            </Button>
          </Box>
        </Box>
      );
    }

    return null;
  };

  // If in confirmation state, show confirmation dialog
  if (confirmationState) {
    return (
      <Modal open={open} onClose={handleClose}>
        <ModalDialog
          size="sm"
          sx={{ 
            maxWidth: '500px',
            width: '90vw'
          }}
        >
          <ModalClose />
          {renderConfirmationContent()}
        </ModalDialog>
      </Modal>
    );
  }

  return (
    <Modal open={open} onClose={handleClose}>
      <ModalDialog
        size="lg"
        sx={{ 
          maxWidth: '900px',
          width: '95vw',
          maxHeight: '90vh',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column'
        }}
      >
        <ModalClose />
        
        {/* Header */}
        <Typography level="h4">
          Version comparison
        </Typography>
        
        <Typography level="body-sm" color="neutral" sx={{ mb: 0 }}>
          Compare your previous version with the current one and selectively undo changes.
        </Typography>
        
        {error && (
          <Alert color="danger" sx={{ mb: 0 }}>
            {error}
          </Alert>
        )}
        
        {/* Selection mode instructions */}
        {selectionMode && (
          <Alert color="primary" sx={{ mb: 0 }}>
            Select the sections you want to revert, then click "Confirm Selection".
          </Alert>
        )}
        
        {/* Scrollable Content Area */}
        <Box sx={{ 
          flex: 1, 
          overflow: 'auto',
          pr: 1
        }}>
          <Box sx={{ 
            display: 'grid', 
            gridTemplateColumns: '1fr 1fr', 
            gap: 2,
            mb: 2
          }}>
            <Box sx={{ 
              p: 1, 
              bgcolor: 'neutral.softBg',
              borderRadius: 'sm',
              textAlign: 'center',
              border: '1px solid',
              borderColor: 'neutral.outlinedBorder'
            }}>
              <Typography level="title-sm" fontWeight="bold" color="neutral">
                Previous
              </Typography>
            </Box>
            <Box sx={{ 
              p: 1, 
              bgcolor: 'primary.softBg',
              borderRadius: 'sm',
              textAlign: 'center',
              border: '1px solid',
              borderColor: 'primary.outlinedBorder'
            }}>
              <Typography level="title-sm" fontWeight="bold" color="primary">
                Current
              </Typography>
            </Box>
          </Box>
            
          {sectionsToShow.length > 0 ? (
            sectionsToShow.map(section => renderSectionComparison(section))
          ) : (
            <Box sx={{ 
              p: 4, 
              textAlign: 'center',
              color: 'text.secondary' 
            }}>
              <Typography level="body-md">
                No content available for comparison.
              </Typography>
            </Box>
          )}
        </Box>
        
        <Divider sx={{ my: 2 }} />
        
        {/* Footer Actions */}
        <Box sx={{ 
          display: 'flex', 
          justifyContent: 'space-between',
          alignItems: 'center'
        }}>
          <Button
            variant="outlined"
            color="neutral"
            onClick={selectionMode ? handleCancelSelection : handleClose}
          >
            {selectionMode ? 'Cancel' : 'Close'}
          </Button>
          
          <Box sx={{ display: 'flex', gap: 2 }}>
            {selectionMode ? (
              <Button
                variant="solid"
                color="warning"
                onClick={handleConfirmSelectiveRevert}
                disabled={selectedSections.length === 0}
              >
                Confirm Selection
              </Button>
            ) : (
              <>
                {/* Show selective revert button only if there are selectable sections with changes */}
                {selectableSectionsWithChanges.length > 0 && (
                  <Button
                    variant="outlined"
                    color="warning"
                    onClick={handleEnterSelectionMode}
                  >
                    Select Section Changes
                  </Button>
                )}
                
                {/* {sectionsWithChanges.length > 0 && (
                  <Button
                    variant="solid"
                    color="danger"
                    onClick={handleConfirmFullRevert}
                  >
                    Undo whole changes
                  </Button>
                )} */}
              </>
            )}
          </Box>
        </Box>
      </ModalDialog>
    </Modal>
  );
};

export default ComparisonModal;