import React, { useState, useEffect } from 'react';
import {
  Typography,
  FormControl,
  FormLabel,
  Radio,
  RadioGroup,
  List,
  ListItem,
  Button,
  Box,
  Textarea,
  Chip,
  IconButton
} from '@mui/joy';

const ResearchIdeasSelector = ({ ideas, combinedTopic, onSelectIdea, onConfirmSelection }) => {
  const [selectedIdea, setSelectedIdea] = useState('');
  const [editingIndex, setEditingIndex] = useState(null);
  const [editValue, setEditValue] = useState('');
  const [allIdeas, setAllIdeas] = useState([]);
  
  // Initialize allIdeas with the AI-generated ideas and the original user topic
  useEffect(() => {
    if (ideas && ideas.length > 0) {
      // Create a copy of ideas that can be edited
      const ideasWithOriginal = [...ideas];
      
      // Add original user topic if it's not already included
      if (combinedTopic && !ideas.includes(combinedTopic)) {
        ideasWithOriginal.unshift(combinedTopic);
      }
      
      setAllIdeas(ideasWithOriginal);
    }
  }, [ideas, combinedTopic]);

  const handleIdeaSelection = (event) => {
    setSelectedIdea(event.target.value);
    if (onSelectIdea) {
      onSelectIdea(event.target.value);
    }
  };
  
  const startEditing = (index, value) => {
    setEditingIndex(index);
    setEditValue(value);
  };
  
  const saveEdit = () => {
    if (editingIndex !== null && editValue.trim()) {
      const updatedIdeas = [...allIdeas];
      updatedIdeas[editingIndex] = editValue.trim();
      setAllIdeas(updatedIdeas);
      
      // If the edited idea was selected, update the selection
      if (selectedIdea === allIdeas[editingIndex]) {
        setSelectedIdea(editValue.trim());
        if (onSelectIdea) {
          onSelectIdea(editValue.trim());
        }
      }
      
      // Exit edit mode
      setEditingIndex(null);
      setEditValue('');
    }
  };
  
  const cancelEdit = () => {
    setEditingIndex(null);
    setEditValue('');
  };

  const handleConfirmSelection = () => {
    console.log('Confirmed selection:', selectedIdea);
    
    // Call the onConfirmSelection prop with the selected idea
    if (onConfirmSelection) {
      onConfirmSelection(selectedIdea);
    }
  };

  return (
    <Box sx={{ mb: 3 }}>
      <FormControl>
        <Typography level="body-sm" sx={{ mb: 0 }}>AI-refined research scope, please select one to process:</Typography>
        <RadioGroup 
          value={selectedIdea} 
          onChange={handleIdeaSelection}
          sx={{ my: 1 }}
        >
          {allIdeas.map((idea, index) => (
            <ListItem 
              key={index} 
              sx={{ 
                mb: 0.1, 
                py: 0.5, 
                borderRadius: 'sm',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'flex-start' 
              }}
            >
              {editingIndex === index ? (
                <Box sx={{ display: 'flex', width: '100%', alignItems: 'center' }}>
                  <Textarea
                    value={editValue}
                    onChange={(e) => setEditValue(e.target.value)}
                    placeholder="Edit research idea"
                    minRows={2}
                    maxRows={5}
                    sx={{ flex: 1 }}
                    autoFocus
                    onKeyPress={(e) => {
                      if (e.key === 'Enter') saveEdit();
                    }}
                  />
                  <Button 
                    size="sm" 
                    variant="plain" 
                    color="primary" 
                    onClick={saveEdit}
                    sx={{ ml: 1 }}
                  >
                    Save
                  </Button>
                  <Button 
                    size="sm" 
                    variant="plain" 
                    color="neutral" 
                    onClick={cancelEdit}
                  >
                    Cancel
                  </Button>
                </Box>
              ) : (
                <Box sx={{ display: 'flex', width: '100%', alignItems: 'center' }}>
                  <Radio 
                    value={idea} 
                    label={
                      <Box sx={{ display: 'flex', alignItems: 'center' }}>
                        {idea}
                        {index === 0 && combinedTopic === idea && (
                          <Chip 
                            size="sm" 
                            color="neutral" 
                            variant="soft" 
                            sx={{ ml: 1 }}
                          >
                            Original
                          </Chip>
                        )}
                      </Box>
                    } 
                    sx={{ flex: 1 }} 
                  />
                  <Button
                    size="sm"
                    variant="plain"
                    color="neutral"
                    onClick={() => startEditing(index, idea)}
                  >
                    Edit
                  </Button>
                </Box>
              )}
            </ListItem>
          ))}
        </RadioGroup>
      </FormControl>
      
      <Box sx={{ display: 'flex', justifyContent: 'flex-start', mt: 2 }}>
        <Button 
          size="sm" 
          variant="outlined" 
          color="primary"
          disabled={!selectedIdea}
          onClick={handleConfirmSelection}
        >
          Confirm
        </Button>
      </Box>
    </Box>
  );
};

export default ResearchIdeasSelector;