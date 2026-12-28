import React from 'react';
import {
  Typography,
  Box,
  Button,
  Stack,
  CircularProgress,
  Alert,
  Link
} from '@mui/joy';

const SelectedPapersList = ({ 
  selectedPapers,
  onRemovePaper,
  onProcessPapers,
  onGenerateDirect,
  processing,
  synthesizing,
  processingStatus,
  selectedResearchIdea,
  onViewPapers  // New prop for reopening the drawer
}) => {
  return (
    <Box sx={{ mb: 2 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
        <Typography level="body-sm">
          Selected papers ({selectedPapers.length})
          {onViewPapers && selectedPapers.length > 0 && (
            <Button 
              size="sm" 
              variant="plain" 
              color="primary"
              onClick={onViewPapers}
              sx={{ ml: 1, p: '2px 8px', minWidth: 'auto', fontSize: '0.75rem' }}
            >
              Edit
            </Button>
          )}
        </Typography>
      </Box>
      
      <Box 
        sx={{ 
          border: '1px solid', 
          borderColor: 'primary.outlinedBorder', 
          borderRadius: 'sm', 
          p: 1,
          bgcolor: 'primary.softBg'
        }}
      >
        {selectedPapers.length > 0 ? (
          selectedPapers.map((paper, index) => (
            <Box 
              key={index} 
              sx={{ 
                display: 'flex', 
                alignItems: 'center', 
                mb: index < selectedPapers.length - 1 ? 1 : 0,
                pb: index < selectedPapers.length - 1 ? 1 : 0,
                borderBottom: index < selectedPapers.length - 1 ? '1px solid' : 'none',
                borderColor: 'primary.outlinedBorder'
              }}
            >
              <Typography level="body-sm" sx={{ flex: 1 }}>
                {paper.Title}
                {paper.URL && (
                  <Link 
                    href={paper.URL} 
                    target="_blank" 
                    rel="noopener noreferrer"
                    size="sm"
                    sx={{ ml: 1 }}
                  >
                    [PDF]
                  </Link>
                )}
              </Typography>
              <Button 
                size="sm" 
                variant="plain" 
                color="danger" 
                onClick={() => onRemovePaper(paper)}
              >
                Remove
              </Button>
            </Box>
          ))
        ) : (
          <Typography level="body-sm" textAlign="center" sx={{ py: 2 }}>
            No papers selected
          </Typography>
        )}
      </Box>
      
      {/* Button Group for both actions */}
      <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
        {/* Process and Synthesize Button */}
        <Button 
          size="sm" 
          variant="solid" 
          color="primary" 
          sx={{ flex: 1 }}
          onClick={onProcessPapers}
          disabled={processing || synthesizing || selectedPapers.length === 0}
          startDecorator={(processing || synthesizing) && selectedPapers.length > 0 ? <CircularProgress size="sm" /> : null}
        >
          {(processing || synthesizing) && selectedPapers.length > 0 ? 
            (processing ? 'Processing...' : 'Synthesizing...') : 
            'Process and synthesize'
          }
        </Button>
        {/* Generate from Idea Button */}
        <Button 
          size="sm" 
          variant="outlined" 
          color="primary"
          sx={{ flex: 1 }}
          onClick={onGenerateDirect}
          disabled={synthesizing || processing || !selectedResearchIdea.trim()}
          startDecorator={synthesizing && selectedPapers.length === 0 ? <CircularProgress size="sm" /> : null}
        >
          {synthesizing && selectedPapers.length === 0 ? 'Generating...' : 'Synthesize directly'}
        </Button>
      </Stack>
      
      {processingStatus && (
        <Alert 
          color="primary" 
          sx={{ mt: 1, mb: 1 }}
        >
          {processingStatus}
        </Alert>
      )}
    </Box>
  );
};

export default SelectedPapersList;