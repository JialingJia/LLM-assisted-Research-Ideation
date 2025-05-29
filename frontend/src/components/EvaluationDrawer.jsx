import React, { useState, useEffect } from 'react';
import {
  Typography,
  Box,
  Button,
  IconButton,
  CircularProgress,
  List,
  ListItem,
  Sheet,
  Tabs,
  TabList,
  Tab,
  TabPanel,
  Drawer,
  Alert,
  Card,
  CardContent,
  Chip,
  Tooltip
} from '@mui/joy';
import CloseIcon from '@mui/icons-material/Close';
import RefreshIcon from '@mui/icons-material/Refresh';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import ReplayIcon from '@mui/icons-material/Replay';
import ThumbUpIcon from '@mui/icons-material/ThumbUp';
import ThumbDownIcon from '@mui/icons-material/ThumbDown';
import ThumbUpOutlinedIcon from '@mui/icons-material/ThumbUpOutlined';
import ThumbDownOutlinedIcon from '@mui/icons-material/ThumbDownOutlined';
import AddIcon from '@mui/icons-material/Add';

import { trackEvaluationFeedback } from './analytics';
import { trackGenerateMoreReflections } from './analytics';

// API URL
// const API_URL = 'http://localhost:5000';
const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';

const ExpandableMessage = ({ message, type = "reflection", index, criteriaId, onFeedback, feedbackState }) => {
  const [expanded, setExpanded] = useState(false);
  
  // Generate a unique ID for this reflection
  const reflectionId = `${criteriaId}-${index}`;
  
  // Get current feedback for this reflection
  const currentFeedback = feedbackState?.[criteriaId]?.[reflectionId]?.feedback || 'neutral';
  
  // Calculate if the message is likely to be longer than 2 lines (approx. 180 chars)
  const isLongMessage = message.length > 180;
  
  // Get the preview text (first 180 chars or full message if shorter)
  const previewText = isLongMessage && !expanded ? `${message.substring(0, 180)}...` : message;
  
  // Get the color scheme based on message type
  const colorScheme = type === "reflection" ? "primary" : "warning";
  
  // Handle feedback
  const handleFeedback = (feedbackType) => (e) => {
    onFeedback(criteriaId, reflectionId, message, feedbackType);
  };
  
  return (
    <Box sx={{ 
      display: 'flex', 
      alignItems: 'flex-start', 
      mb: 1,
      gap: 1 
    }}>
      {/* Feedback buttons in a separate vertical column */}
      <Box sx={{ 
        display: 'flex',
        flexDirection: 'column',
        gap: 0.5,
        pt: 1
      }}>
        <IconButton
          size="sm"
          variant="plain"
          color={currentFeedback === 'positive' ? 'success' : 'neutral'}
          onClick={handleFeedback(currentFeedback === 'positive' ? 'neutral' : 'positive')}
          sx={{ p: 0.5 }}
        >
          {currentFeedback === 'positive' ? 
            <ThumbUpIcon fontSize="small" /> : 
            <ThumbUpOutlinedIcon fontSize="small" />}
        </IconButton>
        
        <IconButton
          size="sm"
          variant="plain"
          color={currentFeedback === 'negative' ? 'danger' : 'neutral'}
          onClick={handleFeedback(currentFeedback === 'negative' ? 'neutral' : 'negative')}
          sx={{ p: 0.5 }}
        >
          {currentFeedback === 'negative' ? 
            <ThumbDownIcon fontSize="small" /> : 
            <ThumbDownOutlinedIcon fontSize="small" />}
        </IconButton>
      </Box>
      
      {/* The reflection message card */}
      <Card 
        variant="soft" 
        color={colorScheme}
        sx={{ 
          flex: 1,
          cursor: isLongMessage ? 'pointer' : 'default',
          transition: 'all 0.2s ease',
          '&:hover': isLongMessage ? { 
            boxShadow: 'sm',
            borderColor: `${colorScheme}.400`
          } : {}
        }}
        onClick={() => isLongMessage && setExpanded(!expanded)}
      >
        <CardContent sx={{ 
          p: 0, 
          position: 'relative',
          pr: isLongMessage ? 3 : 1,
        }}>
          <Typography level="body-sm">
            {previewText}
          </Typography>
          
          {isLongMessage && (
            <IconButton
              size="sm"
              variant="plain"
              color={colorScheme}
              sx={{ 
                position: 'absolute', 
                right: 0, 
                top: '50%', 
                transform: 'translateY(-50%)' 
              }}
              onClick={(e) => {
                e.stopPropagation(); // Prevent card click from triggering
                setExpanded(!expanded);
              }}
            >
              {expanded ? <ExpandLessIcon fontSize="small" /> : <ExpandMoreIcon fontSize="small" />}
            </IconButton>
          )}
        </CardContent>
      </Card>
    </Box>
  );
};

const EvaluationDrawer = ({
  open,
  onClose,
  researchData,
  criteria,
  evaluationResults,
  setEvaluationResults,
  onEvaluationChange,
  onOpenImprovementsModal
}) => {
  // State for managing tabs and improvements
  const [selectedCriteriaTab, setSelectedCriteriaTab] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [isGeneratingMore, setIsGeneratingMore] = useState(false);
  const [hasEvaluated, setHasEvaluated] = useState(false);
  const [error, setError] = useState(null);
  
  // New state for tracking feedback
  const [feedbackData, setFeedbackData] = useState({});
  
  // Check if we have evaluation results when the component mounts or when evaluationResults change
  useEffect(() => {
    if (Object.keys(evaluationResults).length > 0) {
      setHasEvaluated(true);
    }
  }, [evaluationResults]);

  // Reset selected tab when the drawer opens
  useEffect(() => {
    if (open) {
      setSelectedCriteriaTab(0);
      setError(null);
    }
  }, [open]);

  // Handle feedback
  const handleFeedback = (criteriaId, reflectionId, text, feedbackType) => {
    trackEvaluationFeedback();
    setFeedbackData(prev => {
      // Create a new state object
      const newState = { ...prev };
      
      // Initialize the criteriaId object if it doesn't exist
      if (!newState[criteriaId]) {
        newState[criteriaId] = {};
      }
      
      // Set the feedback for this reflection
      newState[criteriaId][reflectionId] = {
        text,
        feedback: feedbackType
      };
      
      return newState;
    });
  };

  // Handle LLM evaluation
  const handleEvaluateWithLLM = async () => {
    // Make sure we have research data and criteria
    if (!researchData.researchIdea || criteria.length === 0) {
      setError('Missing research data or criteria for evaluation');
      return;
    }
    
    setIsLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/evaluate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({
          researchData: {
            researchIdea: researchData.researchIdea,
            literatureSynthesis: researchData.literatureSynthesis,
            researchGoals: researchData.researchGoals,
            studyPlan: researchData.studyPlan
          },
          criteria: criteria
        }),
      });
      
      const data = await response.json();
      
      if (response.ok) {
        // Process evaluation results
        const newEvaluationResults = {};
        
        if (data.evaluation && data.evaluation.evaluations) {
          data.evaluation.evaluations.forEach(evalItem => {
            newEvaluationResults[evalItem.criteriaId] = {
              reflections: evalItem.reflections || [],
              improvements: evalItem.improvements || []
            };
          });
          
          // Update parent component's state
          setEvaluationResults(newEvaluationResults);
          
          if (onEvaluationChange) {
            onEvaluationChange({
              criteria,
              evaluationResults: newEvaluationResults
            });
          }
          
          setHasEvaluated(true);
          
          // Reset feedback data when new evaluation is run
          setFeedbackData({});
        }
      } else {
        setError(data.message || 'Failed to perform evaluation');
      }
    } catch (err) {
      setError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsLoading(false);
    }
  };
  
  // Generate more reflections for a criterion
  const handleGenerateMoreReflections = async (criterionId) => {
    // Find the criterion by ID
    const criterion = criteria.find(c => c.id === criterionId);
    if (!criterion) {
      setError(`Criterion with ID ${criterionId} not found`);
      return;
    }
    
    // Get existing reflections for this criterion
    const existingReflections = evaluationResults[criterionId]?.reflections || [];
    
    trackGenerateMoreReflections();
    setIsGeneratingMore(true);
    setError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/generate_more_reflections`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({
          researchData: {
            researchIdea: researchData.researchIdea,
            literatureSynthesis: researchData.literatureSynthesis,
            researchGoals: researchData.researchGoals,
            studyPlan: researchData.studyPlan
          },
          criterion: criterion,
          existingReflections: existingReflections
        }),
      });
      
      const data = await response.json();
      
      if (response.ok) {
        // Get new reflections
        const newReflections = data.reflections || [];
        
        if (newReflections.length > 0) {
          // Update evaluation results
          const updatedEvaluationResults = { ...evaluationResults };
          
          // Initialize if not present
          if (!updatedEvaluationResults[criterionId]) {
            updatedEvaluationResults[criterionId] = {
              reflections: [],
              improvements: []
            };
          }
          
          // Add new reflections
          updatedEvaluationResults[criterionId].reflections = [
            ...existingReflections,
            ...newReflections
          ];
          
          // Update state
          setEvaluationResults(updatedEvaluationResults);
          
          // Update parent component
          if (onEvaluationChange) {
            onEvaluationChange({
              criteria,
              evaluationResults: updatedEvaluationResults
            });
          }
        } else {
          setError('No new reflections generated. Try again with different criteria.');
        }
      } else {
        setError(data.message || 'Failed to generate more reflections');
      }
    } catch (err) {
      setError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsGeneratingMore(false);
    }
  };

  // Handle opening improvements modal with feedback
  const handleOpenImprovementsWithFeedback = () => {
    // Pass feedback data to parent component
    if (onOpenImprovementsModal) {
      onOpenImprovementsModal(feedbackData);
    }
  };

  // Render the initial state (before evaluation)
  const renderInitialState = () => (
    <Box sx={{ 
      display: 'flex', 
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      height: '100%',
      p: 4
    }}>
      {error && (
        <Alert 
          color="danger" 
          sx={{ width: '100%', mb: 3 }}
        >
          {error}
        </Alert>
      )}
      
      <Typography level="body-md" textAlign="center" sx={{ mb: 4 }}>
        Click the button below to evaluate your research using LLM. 
        This will analyze your research idea, literature synthesis, 
        research goals, and study plan against the defined criteria.
      </Typography>
      
      <Button
        variant="solid"
        color="primary"
        size="lg"
        onClick={handleEvaluateWithLLM}
        disabled={isLoading}
        startDecorator={isLoading ? <CircularProgress size="sm" /> : null}
        sx={{ minWidth: '220px' }}
      >
        {isLoading ? 'Evaluating...' : 'Run LLM Evaluation'}
      </Button>
    </Box>
  );

  // Render the evaluation results
  const renderEvaluationResults = () => (
    <>
      {/* Error message if any */}
      {error && (
        <Box sx={{ 
          mx: 2,
          mt: 2,
          p: 1, 
          bgcolor: 'danger.50', 
          color: 'danger.600',
          borderRadius: 'sm',
          fontSize: 'sm' 
        }}>
          {error}
        </Box>
      )}

      {/* Tabbed interface for criteria evaluations */}
      <Box sx={{ 
        flex: 1, 
        overflow: 'hidden', 
        display: 'flex', 
        flexDirection: 'column',
        // Use the full available height
        height: 'calc(100% - 150px)' // Account for header, research idea, and bottom button
      }}>
        <Tabs
          value={selectedCriteriaTab}
          onChange={(event, value) => setSelectedCriteriaTab(value)}
          sx={{ 
            borderBottom: '1px solid', 
            borderColor: 'divider',
            display: 'flex',
            flexDirection: 'column',
            height: '100%'
          }}
        >
          <TabList
            variant="scrollable"
            sx={{ 
              bgcolor: 'background.body',
              px: 2,
              pt: 1,
              scrollbarWidth: 'none',
              '&::-webkit-scrollbar': { display: 'none' }
            }}
          >
            {criteria.map((criterion, index) => (
              <Tab variant="plain" key={criterion.id}>
                {criterion.name}
              </Tab>
            ))}
          </TabList>

          <Box sx={{ 
            position: 'relative', 
            flex: 1, 
            overflow: 'hidden',
            height: '100%' 
          }}>
            {criteria.map((criterion, index) => {
              const evaluation = evaluationResults[criterion.id];
              const hasReflections = evaluation?.reflections && evaluation.reflections.length > 0;
              
              return (
                <TabPanel 
                  key={criterion.id} 
                  value={index}
                  sx={{ 
                    p: 0, 
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    right: 0,
                    bottom: 0,
                    overflow: 'auto',
                    display: index === selectedCriteriaTab ? 'block' : 'none',
                  }}
                >
                  <Box sx={{ p: 2 }}>
                    <Typography level="body-sm" sx={{ mb: 2, fontStyle: 'italic', color: 'text.secondary' }}>
                      {criterion.description}
                    </Typography>

                    {/* Reflections Section */}
                    {hasReflections && (
                      <Box sx={{ mb: 2 }}>                        
                        <Box sx={{ pl: 0 }}>
                          {evaluation.reflections.map((reflection, idx) => (
                            <ExpandableMessage 
                              key={idx} 
                              message={reflection}
                              type="reflection"
                              index={idx}
                              criteriaId={criterion.id}
                              onFeedback={handleFeedback}
                              feedbackState={feedbackData} 
                            />
                          ))}
                        </Box>
                      </Box>
                    )}

                    {!evaluation && (
                      <Box sx={{ 
                        p: 4, 
                        display: 'flex', 
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: 'text.secondary' 
                      }}>
                        <Typography level="body-sm">
                          No evaluation results for this criteria yet.
                        </Typography>
                      </Box>
                    )}
                    
                    {/* Generate More Reflections Button */}
                    {hasReflections && (
                      <Box sx={{ 
                        display: 'flex',
                        justifyContent: 'center',
                        mt: 2 
                      }}>
                        <Button
                          variant="soft"
                          color="primary"
                          size="sm"
                          onClick={() => handleGenerateMoreReflections(criterion.id)}
                          disabled={isGeneratingMore}
                          startDecorator={isGeneratingMore ? <CircularProgress size="sm" /> : <AddIcon />}
                        >
                          {isGeneratingMore ? 'Generating...' : 'Generate More Reflections'}
                        </Button>
                      </Box>
                    )}
                  </Box>
                </TabPanel>
              );
            })}
          </Box>
        </Tabs>
      </Box>

      {/* Regenerate Research Button - Opens the improvements modal */}
      <Box sx={{ p: 2, borderTop: '1px solid', borderColor: 'divider' }}>
        <Button
          variant="solid"
          color="primary"
          fullWidth
          onClick={handleOpenImprovementsWithFeedback}
        >
          Revise Proposal based on LLM suggestions
        </Button>
      </Box>
    </>
  );

  return (
    <Drawer
      size="lg"
      variant="outlined"
      open={open}
      onClose={onClose}
      anchor="right"
      slotProps={{
        content: {
          sx: {
            width: '450px',
            maxWidth: '100vw',
            bgcolor: 'background.surface',
            p: 0,
            height: '100%',
            display: 'flex',
            flexDirection: 'column'
          }
        }
      }}
    >
      {/* Header with title, refresh button and close button */}
      <Box sx={{ 
        p: 2, 
        borderBottom: '1px solid', 
        borderColor: 'divider',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between'
      }}>
        <Typography level="title-lg">Research Evaluation</Typography>
        <Box sx={{ display: 'flex', gap: 1 }}>
          {/* Only show refresh button when we have evaluation results */}
          {hasEvaluated && (
            <Tooltip title="Re-run evaluation" placement="bottom">
              <IconButton 
                onClick={handleEvaluateWithLLM} 
                variant="plain" 
                color="primary"
                disabled={isLoading}
              >
                {isLoading ? <CircularProgress size="sm" /> : <RefreshIcon />}
              </IconButton>
            </Tooltip>
          )}
          <IconButton onClick={onClose} variant="plain" color="neutral">
            <CloseIcon />
          </IconButton>
        </Box>
      </Box>

      {/* Research Idea Display */}
      <Box sx={{ p: 2, borderBottom: '1px solid', borderColor: 'divider' }}>
        {/* <Typography level="title-sm">Research Idea:</Typography>
        <Typography level="body-md" sx={{ mt: 1, mb: 1 }}>
          {researchData.researchIdea || "No research idea provided"}
        </Typography> */}
        <Typography level="body-sm" fontWeight="light" sx={{ color: "text.secondary", fontStyle: 'italic' }}>
            Below are the LLM's reflections on the current research proposal. Click each point for more detailed insights, give thumbs up/down feedback, or generate additional reflections.
        </Typography>
      </Box>

      {/* Display different content based on whether we have evaluated yet */}
      {hasEvaluated ? renderEvaluationResults() : renderInitialState()}
    </Drawer>
  );
};

export default EvaluationDrawer;