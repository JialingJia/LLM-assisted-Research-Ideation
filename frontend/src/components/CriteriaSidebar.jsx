import React, { useState } from 'react';
import {
  Typography, 
  Box, 
  Button, 
  Stack, 
  Divider, 
  IconButton, 
  Input,
  Card, 
  FormControl, 
  CircularProgress,
  Textarea, 
} from '@mui/joy';
import DeleteIcon from '@mui/icons-material/Delete';
import RefreshIcon from '@mui/icons-material/SmartToy';
import EvaluationDrawer from './EvaluationDrawer';
import ImprovementsModal from './ImprovementsModal';
import { trackResearchRegeneration } from './analytics';

import { trackCustomImprovement } from './analytics';

// API URL
// const API_URL = 'http://localhost:5000';
const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';

const DEFAULT_CRITERIA = [
  { 
    id: 1, 
    name: 'Novelty', 
    description: 'The research idea presents a new and original contribution to the field.'
  },
  { 
    id: 2, 
    name: 'Feasibility', 
    description: 'The research can be completed with available resources and within a reasonable timeframe.'
  },
  { 
    id: 3, 
    name: 'Impact', 
    description: 'The research has potential to make a significant contribution to theory or practice.'
  },
];

const CriteriaSidebar = ({ 
  onEvaluationChange,
  onRefineResearch,
  researchData = {
    researchIdea: '',
    literatureSynthesis: '',
    researchGoals: '',
    studyPlan: ''
  },
  allowCustomImprovements = true,
  allowSuggestedImprovements = true,
  allowEvaluationStep = true,
  autoSelectAllImprovements = false
}) => {
  // State management
  const [criteria, setCriteria] = useState(DEFAULT_CRITERIA);
  const [isEditMode, setIsEditMode] = useState(false);
  const [evaluationResults, setEvaluationResults] = useState({});
  const [error, setError] = useState(null);
  const [isGeneratingCriteria, setIsGeneratingCriteria] = useState(false);
  
  // State for the evaluation drawer
  const [evaluationDrawerOpen, setEvaluationDrawerOpen] = useState(false);
  
  // State for the improvements modal
  const [improvementsModalOpen, setImprovementsModalOpen] = useState(false);
  const [selectedImprovements, setSelectedImprovements] = useState([]);
  const [customImprovement, setCustomImprovement] = useState('');
  const [customImprovements, setCustomImprovements] = useState([]);
  const [allAvailableImprovements, setAllAvailableImprovements] = useState([]);
  const [generateNewIdea, setGenerateNewIdea] = useState(false);
  const [isRefining, setIsRefining] = useState(false);
  const [refineError, setRefineError] = useState(null);
  
  // State for user feedback and loading improvements
  const [feedbackData, setFeedbackData] = useState({});
  const [isLoadingImprovements, setIsLoadingImprovements] = useState(false);

  // State for tracking direct refinement loading
  const [isDirectRefinementLoading, setIsDirectRefinementLoading] = useState(false);

  const hasResearchData = 
    Boolean(researchData.researchIdea) && 
    Boolean(researchData.literatureSynthesis) && 
    Boolean(researchData.researchGoals) && 
    Boolean(researchData.studyPlan);
  
  // Set evaluation conditions
  const [lastEvaluatedContent, setLastEvaluatedContent] = useState(null);
  const [lastEvaluationTimestamp, setLastEvaluationTimestamp] = useState(null);
  const [isUsingCachedResults, setIsUsingCachedResults] = useState(false);
  
  const hasContentChanged = (currentContent, previousContent) => {
    if (!previousContent) return true; // No previous content means it has changed
    
    // Compare relevant fields
    return (
      currentContent.researchIdea !== previousContent.researchIdea ||
      currentContent.literatureSynthesis !== previousContent.literatureSynthesis ||
      currentContent.researchGoals !== previousContent.researchGoals ||
      currentContent.studyPlan !== previousContent.studyPlan
    );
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

  // Handle switching to edit mode
  const handleEditMode = () => {
    setIsEditMode(true);
  };
  
  // Handle saving and exiting edit mode
  const handleSave = () => {
    setIsEditMode(false);
    
    if (onEvaluationChange) {
      onEvaluationChange({
        criteria,
        evaluationResults
      });
    }
  };
  
  // Function to generate a criteria using LLM
  const generateNewCriteria = async () => {
    setIsGeneratingCriteria(true);
    setError(null);

    try {
      // Create a fallback research idea if none is provided
      const researchIdea = researchData.researchIdea || "Generic research evaluation";
      
      const response = await fetch(`${API_URL}/api/generate_criteria`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({
          existing_criteria: criteria,
          research_idea: researchIdea
        }),
      });
      
      const data = await response.json();
      
      if (response.ok && data.criteria) {
        // Create a new criteria with the LLM-generated content
        const newId = Math.max(0, ...criteria.map(c => c.id)) + 1;
        const newCriteria = [
          ...criteria,
          { 
            id: newId, 
            name: data.criteria.name, 
            description: data.criteria.description 
          }
        ];
        
        setCriteria(newCriteria);
        
        if (onEvaluationChange) {
          onEvaluationChange({
            criteria: newCriteria,
            evaluationResults
          });
        }
      } else {
        // If LLM generation failed, fall back to a default criteria
        const newId = Math.max(0, ...criteria.map(c => c.id)) + 1;
        const newCriteria = [
          ...criteria,
          { 
            id: newId, 
            name: 'New Criteria', 
            description: 'Add description here' 
          }
        ];
        
        setCriteria(newCriteria);
        
        if (onEvaluationChange) {
          onEvaluationChange({
            criteria: newCriteria,
            evaluationResults
          });
        }
        
        // Show the error message
        setError(data.message || 'Failed to generate new criteria - using default instead');
      }
    } catch (err) {
      // If an exception occurs, fall back to a default criteria
      const newId = Math.max(0, ...criteria.map(c => c.id)) + 1;
      const newCriteria = [
        ...criteria,
        { 
          id: newId, 
          name: 'New Criteria', 
          description: 'Add description here' 
        }
      ];
      
      setCriteria(newCriteria);
      
      if (onEvaluationChange) {
        onEvaluationChange({
          criteria: newCriteria,
          evaluationResults
        });
      }
      
      setError('Error connecting to the server - using default criteria instead.');
      console.error('Error:', err);
    } finally {
      setIsGeneratingCriteria(false);
    }
  };
  
  // Handle adding/deleting a criteria and field changes
  const handleAddCriteria = () => generateNewCriteria();
  
  const handleDeleteCriteria = (id) => {
    const updatedCriteria = criteria.filter(item => item.id !== id);
    setCriteria(updatedCriteria);
    
    // Also remove the evaluation for this criteria
    const updatedEvaluation = { ...evaluationResults };
    delete updatedEvaluation[id];
    setEvaluationResults(updatedEvaluation);
    
    if (onEvaluationChange) {
      onEvaluationChange({
        criteria: updatedCriteria,
        evaluationResults: updatedEvaluation
      });
    }
  };
  
  const handleNameChange = (id, value) => {
    const updatedCriteria = criteria.map(item => 
      item.id === id ? { ...item, name: value } : item
    );
    setCriteria(updatedCriteria);
  };
  
  const handleDescriptionChange = (id, value) => {
    const updatedCriteria = criteria.map(item => 
      item.id === id ? { ...item, description: value } : item
    );
    setCriteria(updatedCriteria);
  };

  // Handle direct refinement (skipping evaluation for medium and minimum version)
  const handleDirectRefinement = async () => {
    if (!hasResearchData) {
      setError('Missing research data. Please complete all research sections first.');
      return;
    }
    
    // Check if we already have evaluation results for this content
    if (
      Object.keys(evaluationResults).length > 0 &&
      !hasContentChanged(researchData, lastEvaluatedContent)
    ) {
      console.log("Using existing evaluation results");
      setIsUsingCachedResults(true);
      
      // Create automatic feedback data from existing evaluations
      const automaticFeedback = {};
      
      Object.keys(evaluationResults).forEach(criteriaId => {
        automaticFeedback[criteriaId] = {};
        
        evaluationResults[criteriaId].reflections.forEach((reflection, idx) => {
          const reflectionId = `${criteriaId}-${idx}`;
          automaticFeedback[criteriaId][reflectionId] = {
            text: reflection,
            feedback: 'positive' 
          };
        });
      });
      
      // Store feedback data
      setFeedbackData(automaticFeedback);
      
      // Open the improvements modal to show existing results
      setImprovementsModalOpen(true);
      
      // If we already have improvements, just show them
      if (allAvailableImprovements.length > 0) {
        // Nothing to load, we're using existing improvements
        return;
      }
      
      // If we have evaluations but no improvements, generate improvements
      generateImprovementsWithFeedback(automaticFeedback);
      return;
    }
    
    // No valid results exist or content has changed - proceed with fresh API calls
    setIsUsingCachedResults(false);
    setIsDirectRefinementLoading(true);
    setError(null);
    
    try {
      // First, create automatic evaluation reflections using the API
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
          
          // Update evaluation results state
          setEvaluationResults(newEvaluationResults);
          
          // Notify parent of evaluation change
          if (onEvaluationChange) {
            onEvaluationChange({
              criteria,
              evaluationResults: newEvaluationResults
            });
          }
          
          // Create automatic feedback data (mark all reflections as positive)
          const automaticFeedback = {};
          
          Object.keys(newEvaluationResults).forEach(criteriaId => {
            automaticFeedback[criteriaId] = {};
            
            newEvaluationResults[criteriaId].reflections.forEach((reflection, idx) => {
              const reflectionId = `${criteriaId}-${idx}`;
              automaticFeedback[criteriaId][reflectionId] = {
                text: reflection,
                feedback: 'positive' 
              };
            });
          });
          
          // Store feedback data
          setFeedbackData(automaticFeedback);
          
          // Store current research state as last evaluated
          setLastEvaluatedContent({...researchData});
          setLastEvaluationTimestamp(new Date());
          
          // Important - open the modal BEFORE calling the generate improvements function
          // This ensures the modal is visible while improvements are loading
          setImprovementsModalOpen(true);
          
          // Then call the generate improvements function manually
          generateImprovementsWithFeedback(automaticFeedback);
          
        } else {
          setError('Failed to generate evaluation data for refinement');
        }
      } else {
        setError(data.message || 'Failed to generate evaluation data for refinement');
      }
    } catch (err) {
      setError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsDirectRefinementLoading(false);
    }
  };
  
  // Open evaluation drawer
  const handleOpenEvaluationDrawer = () => {
    if (!hasResearchData) {
      setError('Missing research data. Please complete all research sections first.');
      return;
    }
    
    // Just open the drawer
    setEvaluationDrawerOpen(true);
  };

  // Open improvements modal with feedback data
  const handleOpenImprovementsModal = (feedback) => {
    if (!hasResearchData || Object.keys(evaluationResults).length === 0) {
      setRefineError('Missing research data or evaluation results');
      return;
    }
    
    // Store feedback data
    if (feedback) {
      setFeedbackData(feedback);
    }
    
    // Generate improvements based on feedback
    generateImprovementsWithFeedback(feedback);
  };
  
  // Generate improvements based on feedback
  const generateImprovementsWithFeedback = async (feedback) => {
    setIsLoadingImprovements(true);
    setRefineError(null);
    
    // Open modal immediately to show loading state
    setImprovementsModalOpen(true);
    
    // Check if we can reuse existing improvements data
    if (
      isUsingCachedResults && 
      allAvailableImprovements.length > 0
    ) {
      console.log("Using existing improvement suggestions");
      
      // If autoSelectAllImprovements is true, select all improvements automatically
      if (autoSelectAllImprovements) {
        const allImprovementIds = allAvailableImprovements.map(imp => imp.id);
        setSelectedImprovements(allImprovementIds);
      }
      
      // No need to make an API call
      setIsLoadingImprovements(false);
      return;
    }
    
    try {
      // Use the provided feedback or the state feedback
      const feedbackToUse = feedback || feedbackData;
      
      // Make API call to generate improvements based on feedback
      const response = await fetch(`${API_URL}/api/generate_improvements`, {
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
          criteria: criteria,
          feedbackData: feedbackToUse
        }),
      });
      
      const data = await response.json();
      
      if (response.ok) {
        // Process improvements data
        const improvementsList = [];
        
        if (data.improvements && data.improvements.length > 0) {
          // Format improvements for the UI
          data.improvements.forEach(item => {
            const criteriaId = item.criteriaId;
            const criteriaName = item.criteriaName;
            
            // Add each suggestion as a separate improvement
            item.suggestions.forEach((suggestion, idx) => {
              improvementsList.push({
                id: `${criteriaId}-${idx}`,
                criteriaId: criteriaId,
                criteriaName: criteriaName,
                text: suggestion,
                selected: false
              });
            });
          });
          
          // Update state
          setAllAvailableImprovements(improvementsList);

          // If autoSelectAllImprovements is true, select all improvements automatically
          if (autoSelectAllImprovements) {
            const allImprovementIds = improvementsList.map(imp => imp.id);
            setSelectedImprovements(allImprovementIds);
          } else {
            setSelectedImprovements([]);
          }

          setCustomImprovements([]);
          setCustomImprovement('');
        } else {
          setRefineError('No improvement suggestions generated. Try providing more feedback.');
        }
      } else {
        setRefineError(data.message || 'Failed to generate improvements');
      }
    } catch (err) {
      setRefineError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsLoadingImprovements(false);
    }
  };

  // Add a custom improvement
  const handleAddCustomImprovement = () => {
    if (!customImprovement.trim()) return;

    trackCustomImprovement();
    
    const newImprovement = {
      id: `custom-${Date.now()}`,
      criteriaId: 0, // 0 indicates custom
      criteriaName: 'Custom',
      text: customImprovement,
      selected: true
    };
    
    setCustomImprovements(prev => [...prev, newImprovement]);
    setCustomImprovement('');
  };

  // Handle improvement selection actions
  const handleDeleteCustomImprovement = (improvementId) => {
    setCustomImprovements(prev => prev.filter(imp => imp.id !== improvementId));
  };
  
  const handleImprovementToggle = (improvementId) => {
    setSelectedImprovements(prev => {
      if (prev.includes(improvementId)) {
        return prev.filter(id => id !== improvementId);
      } else {
        return [...prev, improvementId];
      }
    });
  };
  
  const handleCustomImprovementToggle = (improvementId) => {
    setCustomImprovements(prev => {
      const exists = prev.find(imp => imp.id === improvementId);
      
      if (exists) {
        return prev.map(imp => 
          imp.id === improvementId 
            ? { ...imp, selected: !imp.selected } 
            : imp
        );
      }
      
      return prev;
    });
  };

  // Function to get all selected improvements for refinement
  const getSelectedImprovements = () => {
    if (autoSelectAllImprovements) {
      // For minimum variant, use all improvements
      return allAvailableImprovements.map(imp => ({
        id: imp.id,
        criteriaId: imp.criteriaId,
        criteriaName: imp.criteriaName,
        text: imp.text,
        selected: true
      }));
    }
    
    // Get selected LLM-generated improvements
    const llmImprovements = allAvailableImprovements
      .filter(imp => selectedImprovements.includes(imp.id));
    
    // Get selected custom improvements
    const selected = customImprovements.filter(imp => imp.selected);
    
    return [...llmImprovements, ...selected];
  };

  // Handle refinement with selected improvements
  const handleConfirmImprovements = async () => {
    // Get improvements based on selection or auto-selection
    const improvementsToUse = getSelectedImprovements();
    
    // Validate that at least one improvement is selected (if not auto-selecting)
    if (!autoSelectAllImprovements && improvementsToUse.length === 0) {
      setRefineError('Please select at least one improvement or add a custom one');
      return;
    }
    
    setImprovementsModalOpen(false);
    setIsRefining(true);
    setRefineError(null);

    trackResearchRegeneration();
    
    try {
      // Prepare modified evaluation criteria with improvements
      const modifiedEvaluationCriteria = criteria.map(item => {
        // Find improvements for this criteria
        const criteriaImprovements = improvementsToUse
          .filter(imp => imp.criteriaId === item.id || imp.criteriaId === 0) // Include custom
          .map(imp => imp.text);
        
        // Get reflections from original evaluation and include feedback
        const originalEval = evaluationResults[item.id] || {};
        const reflections = originalEval.reflections || [];
        
        // Add feedback data if available
        const reflectionsWithFeedback = reflections.map((reflection, idx) => {
          const reflectionId = `${item.id}-${idx}`;
          const feedback = feedbackData[item.id]?.[reflectionId]?.feedback || 'neutral';
          
          return {
            text: reflection,
            feedback: feedback
          };
        });
        
        return {
          id: item.id,
          name: item.name,
          description: item.description,
          reflections: reflectionsWithFeedback,
          improvements: criteriaImprovements
        };
      });
      
      // Add an extra criteria for custom improvements if needed
      const customImps = improvementsToUse.filter(imp => imp.criteriaId === 0);
      if (customImps.length > 0 && !modifiedEvaluationCriteria.find(c => c.id === 0)) {
        modifiedEvaluationCriteria.push({
          id: 0,
          name: 'Custom Improvements',
          description: 'User-defined improvements',
          reflections: [],
          improvements: customImps.map(imp => imp.text)
        });
      }
      
      // Call the parent's onRefineResearch handler with the modified criteria
      if (onRefineResearch) {
        await onRefineResearch(modifiedEvaluationCriteria, generateNewIdea);
      }
    } catch (err) {
      setRefineError('Error refining research. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsRefining(false);
    }
  };

  // Force re-run improvement
  const handleForceRefreshEvaluation = async () => {
    // Always set loading state and clear errors
    setIsLoadingImprovements(true);
    setRefineError(null);
    
    // Force the system to generate new improvements rather than reusing cached ones
    setIsUsingCachedResults(false);
    
    try {
      // Get the current feedback data - this should contain user feedback if any has been provided
      const currentFeedback = feedbackData;
      
      // Log for debugging
      console.log("Refreshing improvements with feedback:", currentFeedback);
      
      // IMPORTANT: Call the API directly with the current feedback
      // This ensures new improvements are generated based on current feedback
      const response = await fetch(`${API_URL}/api/generate_improvements`, {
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
          criteria: criteria,
          feedbackData: currentFeedback
        }),
      });
      
      const data = await response.json();
      
      if (response.ok) {
        // Process improvements data
        const improvementsList = [];
        
        if (data.improvements && data.improvements.length > 0) {
          // Format improvements for the UI
          data.improvements.forEach(item => {
            const criteriaId = item.criteriaId;
            const criteriaName = item.criteriaName;
            
            // Add each suggestion as a separate improvement
            item.suggestions.forEach((suggestion, idx) => {
              improvementsList.push({
                id: `${criteriaId}-${idx}`,
                criteriaId: criteriaId,
                criteriaName: criteriaName,
                text: suggestion,
                selected: false
              });
            });
          });
          
          // Update state with new improvements
          setAllAvailableImprovements(improvementsList);

          // Handle auto-selection behavior
          if (autoSelectAllImprovements) {
            const allImprovementIds = improvementsList.map(imp => imp.id);
            setSelectedImprovements(allImprovementIds);
          } else {
            // In full mode, don't auto-select
            setSelectedImprovements([]);
          }
        } else {
          setRefineError('No improvement suggestions generated. Try providing more feedback.');
        }
      } else {
        setRefineError(data.message || 'Failed to generate improvements');
      }
    } catch (err) {
      setRefineError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsLoadingImprovements(false);
    }
  };

  // All handler and state functions for improvements modal
  const improvementsModalProps = {
    open: improvementsModalOpen,
    onClose: () => setImprovementsModalOpen(false),
    isLoading: isLoadingImprovements,
    isRefining,
    error: refineError,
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
    onRefreshEvaluation: handleForceRefreshEvaluation,
    formatTimeAgo
  };

  return (
    <Box>
      {/* Criteria Header */}
      <Box sx={{ 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center',
        mb: 2
      }}>
        <Typography level="title-md">
          Criteria
        </Typography>
        {!isEditMode ? (
          <Button 
            size="sm" 
            variant="plain" 
            color="primary"
            onClick={handleEditMode}
            sx={{ color: 'primary.500' }}
          >
            Edit
          </Button>
        ) : (
          <Stack direction="row" spacing={1}>
            <Button 
              size="sm" 
              variant="outlined" 
              color="primary"
              onClick={handleAddCriteria}
              disabled={isGeneratingCriteria}
              startDecorator={isGeneratingCriteria ? <CircularProgress size="sm" /> : null}
            >
              {isGeneratingCriteria ? 'Generating...' : 'Add'}
            </Button>
            <Button 
              size="sm" 
              variant="solid" 
              color="primary"
              onClick={handleSave}
            >
              Save
            </Button>
          </Stack>
        )}
      </Box>
      
      {/* Error message */}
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
      
      {/* Criteria list */}
      <Stack spacing={1}>
        {criteria.map((item) => (
          <Card
            key={item.id}
            variant="outlined"
            sx={{ 
              p: 2, 
              backgroundColor: 'rgba(233, 245, 250, 0.5)',
              border: 'none'
            }}
          >
            {isEditMode ? (
              <Box sx={{ position: 'relative' }}>
                <FormControl sx={{ mb: 1.5 }}>
                  <Input
                    size="sm"
                    placeholder="Criteria name"
                    value={item.name}
                    onChange={(e) => handleNameChange(item.id, e.target.value)}
                    sx={{ width: '100%' }}
                  />
                </FormControl>
                <FormControl>
                  <Textarea
                    size="sm"
                    placeholder="Description"
                    value={item.description}
                    onChange={(e) => handleDescriptionChange(item.id, e.target.value)}
                    sx={{ width: '100%' }}
                  />
                </FormControl>
                <IconButton
                  size="sm"
                  color="danger"
                  variant="plain"
                  onClick={() => handleDeleteCriteria(item.id)}
                  sx={{ 
                    position: 'absolute', 
                    top: 0, 
                    right: 0
                  }}
                >
                  <DeleteIcon />
                </IconButton>
              </Box>
            ) : (
              <Box>
                <Typography level="body-sm" fontWeight="bold">
                  {item.name}
                </Typography>
                <Typography 
                  level="body-sm" 
                  sx={{ 
                    color: 'text.secondary',
                    overflowWrap: 'break-word', 
                    wordWrap: 'break-word',
                    wordBreak: 'break-word',
                    hyphens: 'auto',
                    whiteSpace: 'normal'
                  }}
                >
                  {item.description}
                </Typography>
              </Box>
            )}
          </Card>
        ))}
      </Stack>
      
      <Divider sx={{ my: 2 }} />
      
      {/* Evaluate/Revise Button */}
      <Box sx={{ mt: 3, display: 'flex', justifyContent: 'center' }}>
        <Button
          variant="solid"
          color="primary"
          fullWidth
          onClick={allowEvaluationStep ? handleOpenEvaluationDrawer : handleDirectRefinement}
          disabled={!hasResearchData || isDirectRefinementLoading}
          startDecorator={isDirectRefinementLoading ? <CircularProgress size="sm" /> : <RefreshIcon />}
        >
          {isDirectRefinementLoading ? 'Analyzing Research...' : 
            (allowEvaluationStep ? "Use LLM for Evaluation and Revision" : "Revise Proposal based on LLM suggestions")}
        </Button>
      </Box>
      
      {/* Evaluation Drawer Component */}
      <EvaluationDrawer 
        open={evaluationDrawerOpen}
        onClose={() => setEvaluationDrawerOpen(false)}
        criteria={criteria}
        evaluationResults={evaluationResults}
        setEvaluationResults={setEvaluationResults}
        onEvaluationChange={onEvaluationChange}
        researchData={researchData}
        onOpenImprovementsModal={handleOpenImprovementsModal}
      />
      
      {/* Improvements Modal Component */}
      <ImprovementsModal {...improvementsModalProps} />
    </Box>  
  );
};

export default CriteriaSidebar;