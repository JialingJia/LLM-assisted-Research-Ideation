import React, { useState, useEffect, useRef } from 'react';
import {
  Typography,
  Box,
  Button,
  CircularProgress,
  Alert,
  IconButton
} from '@mui/joy';
import SearchIcon from '@mui/icons-material/Search';
import SearchResultsDrawer from './SearchResultsDrawer';
import SynthesisEditor from './SynthesisEditor';
import { trackProcessSynthesis } from './analytics';
import CompareButton from './CompareButton';

// API URL
// const API_URL = 'http://localhost:5000';
const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';

const LiteratureExploration = ({ 
  selectedArticles = [], 
  onToggleArticle, 
  onSummarize,
  onRevise,
  onSync,
  onUpdateFullResearch,
  selectedResearchIdea = "",
  synthesis = "",
  formattedSynthesis = "",
  references = "",
  formattedReferences = "",
  citationMap = {},
  isProcessing = false,
  allowContentEditing = true,
  allowLLMInstructions = true,
  allowLiteratureSearch = true,
  allowTextRevise = true,
  showCompareButton = false,
  onCompare = null,
  onCreateSnapshot = null,
}) => {
  // State declarations
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedPapers, setSelectedPapers] = useState([]);
  const [localSynthesis, setLocalSynthesis] = useState(synthesis);
  const [editableSynthesis, setEditableSynthesis] = useState('');
  const [isEditing, setIsEditing] = useState(false);
  const [synthesizing, setSynthesizing] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [processingStatus, setProcessingStatus] = useState(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [isApiUpdate, setIsApiUpdate] = useState(false);
  const [isSaveInitiated, setIsSaveInitiated] = useState(false);

  const prevStateRef = useRef({
      synthesis,
    });
    
  // Parse the synthesis content to separate main text from references
  const processAndSynthesizePapers = async () => {
    if (selectedPapers.length === 0) {
      alert('Please select at least one paper to process');
      return;
    }

    if (onCreateSnapshot) {
      onCreateSnapshot();
    }

    trackProcessSynthesis();
    
    console.log("processAndSynthesizePapers called, setting isApiUpdate=true");
    setIsApiUpdate(true);
    
    // Force reset editability state before proceeding
    setIsEditing(false);
    setEditableSynthesis(''); // Temporarily clear content to force refresh
    
    // Create an instruction that indicates this is processing papers
    const instruction = `Process and synthesize the following selected papers: ${selectedPapers.map(p => p.Title).join(", ")}`;
    
    // Short delay to ensure state updates propagate
    setTimeout(() => {
      // Call handleReviseWithInstruction with this instruction
      handleReviseWithInstruction(instruction);
    }, 10);
  };

  // Function to generate synthesis directly without papers
  const generateDirectSynthesis = async (userInstruction = '') => {
    // Use the selectedResearchIdea if available, otherwise fall back to searchQuery
    const synthesisQuery = selectedResearchIdea || searchQuery;
    
    const enhancedQuery = `
      Primary research topic: ${synthesisQuery}
      Specific query expansion instructions: ${userInstruction}
    `;
    
    if (!synthesisQuery.trim()) {
      alert('No research idea selected. Please select or define a research idea first.');
      return;
    }
    
    // Determine if we're processing papers or doing a direct synthesis
    const isProcessingPapers = userInstruction.startsWith('Process and synthesize the following');
    
    // Set appropriate loading state
    if (isProcessingPapers) {
      setProcessing(true);
      if (!processingStatus) {
        setProcessingStatus('Processing selected papers...');
      }
    } else {
      setSynthesizing(true);
      setProcessingStatus('Generating synthesis for research idea...');
    }
    
    setError(null);
    
    try {
      // If processing papers, do the download step first
      if (isProcessingPapers && selectedPapers.length > 0) {
        setProcessingStatus('Step 1/2: Downloading and processing papers...');
        
        const downloadResponse = await fetch(`${API_URL}/api/download`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            papers: selectedPapers
          }),
        });
        
        const downloadData = await downloadResponse.json();
        
        if (!downloadResponse.ok) {
          throw new Error(downloadData.message || 'Failed to download and process papers');
        }
        
        setProcessingStatus(`Step 2/2: Generating synthesis from papers...`);
      } else {
        setProcessingStatus(`Generating literature synthesis for "${synthesisQuery}"...${userInstruction ? ' with custom instructions' : ''}`);
      }
  
      // Get paper IDs for the API call
      const paperIds = selectedPapers.length > 0 
          // ? selectedPapers.map(paper => paper.Id || paper.DOI || paper.Title).filter(id => id)
          ? selectedPapers.map(paper => paper.Title || paper.DOI || paper.URL).filter(id => id)
          : [];
          
      console.log('selected paper:', paperIds)
      
      // Make the synthesize API call
      const synthesisResponse = await fetch(`${API_URL}/api/synthesize`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: enhancedQuery,
          specific_file_ids: paperIds,
          instruction: userInstruction || '',
          literature: localSynthesis
        }),
      });
      
      const synthesisData = await synthesisResponse.json();
      
      if (!synthesisResponse.ok) {
        throw new Error(synthesisData.message || 'Failed to generate synthesis');
      }
      
      setProcessingStatus('Processing synthesis results...');

      const urlMapping = synthesisData.url_mapping || {};
      console.log("URL mapping from synthesize API:", synthesisData.url_mapping);
      
      const { mainText, references } = parseSynthesisContent(synthesisData.synthesis);
      
      // Update content - this happens for both flows
      setLocalSynthesis(mainText);
      setEditableSynthesis(mainText);
      setProcessingStatus('Synthesis completed successfully!');
      setDrawerOpen(false);
  
      console.log("Synthesis completed successfully:", mainText);
      
      if (onSummarize) {
        onSummarize(mainText, references, urlMapping);
      }
      
    } catch (err) {
      console.error('Error generating synthesis:', err);
      setError(err.message || 'An error occurred while generating synthesis');
      setProcessingStatus(null);
    } finally {
      // Reset the appropriate loading state
      if (isProcessingPapers) {
        setProcessing(false);
      } else {
        setSynthesizing(false);
      }
    }
  };
  
  // Update synthesis when prop changes
  useEffect(() => {
    const prevState = prevStateRef.current;
    
    // Detect API updates: content changed during/after processing/synthesizing
    if (synthesis !== prevState.synthesis && !isSaveInitiated) {
      console.log("Detected API update for literature synthesis:", {
        prevSynthesis: prevState.synthesis?.length,
        newSynthesis: synthesis?.length
      });
      
      // Flag as API update
      setIsApiUpdate(true);

      // Clear local content first to break any stale references
      setLocalSynthesis('');
      setEditableSynthesis('');
      
      setTimeout(() => {
        setLocalSynthesis(synthesis);
        setEditableSynthesis(synthesis);
      }, 10);
      
    } else {
      // For regular updates, just update the reference
      setIsApiUpdate(false);
    }
    
    // Update reference
    prevStateRef.current = {
      synthesis,
      isProcessing,
      synthesizing
    };
  }, [synthesis, isProcessing, synthesizing]);
  
  // Update search query when selected research idea changes
  useEffect(() => {
    if (selectedResearchIdea) {
      setSearchQuery(selectedResearchIdea);
    }
  }, [selectedResearchIdea]);

  // Function to handle paper search
  const handleSearch = async (query) => {
    if (!query.trim()) return;
    
    setLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: query,
          source: 'both', // search both Semantic Scholar and arXiv
          limit: 50 // limit to 20 results
        }),
      });
      
      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Failed to search papers');
      }
      
      setSearchResults(data.results);
    } catch (err) {
      console.error('Error searching papers:', err);
      setError(err.message || 'An error occurred while searching papers');
    } finally {
      setLoading(false);
    }
  };

  // Function to toggle paper selection
  const togglePaperSelection = (paper) => {
    setSelectedPapers(prev => {
      // Check if paper is already selected (by comparing titles)
      const isSelected = prev.some(p => p.Title === paper.Title);
      
      if (isSelected) {
        // Remove from selection
        return prev.filter(p => p.Title !== paper.Title);
      } else {
        // Add to selection
        return [...prev, paper];
      }
    });
  };

  // Function to parse synthesis content and separate main text from references
  const parseSynthesisContent = (content) => {
    if (!content) {
      return { mainText: '', references: '' };
    }
    
    // Look for the References section
    const referencesMatch = content.match(/References:\s*([\s\S]*)$/i);
    
    if (referencesMatch) {
      // Extract references
      const references = referencesMatch[0].trim();
      
      // Get main text by removing references section
      const mainText = content.replace(referencesMatch[0], '').trim();
      
      return { mainText, references };
    } else {
      // If no references section found, return the whole content as main text
      return { mainText: content, references: '' };
    }
  };

  // New function to handle revision with user instruction
  const handleReviseWithInstruction = (userInstruction) => {

    if (onCreateSnapshot) {
      onCreateSnapshot();
    }

    setIsApiUpdate(true);
  
    if (!userInstruction.trim()) {
      alert('Please provide an instruction for the revision.');
      return;
    }
    
    // Check if this is a paper processing instruction (optional)
    const isPaperProcessing = userInstruction.startsWith('Process and synthesize the following');
    
    // If we're processing papers specifically, we might want additional logic here
    if (isPaperProcessing && selectedPapers.length > 0) {
      // Special handling for paper processing
      setProcessing(true);
      setProcessingStatus('Step 1/2: Downloading and processing papers...');
    }
    
    // Call the generateDirectSynthesis with the user instruction
    generateDirectSynthesis(userInstruction);
    
    // If there's an external onRevise handler, call it too
    if (onRevise) {
      onRevise(userInstruction);
    }
  };

  // Handle save synthesis - now just handles the main content
  // References are managed centrally in App.jsx
  const handleSaveSynthesis = (editedContent) => {
    setIsSaveInitiated(true);
    console.log("Saving edited literature synthesis:", editedContent);
    
    // Check if edited content has citation formatting
    const hasCitations = editedContent.includes('[CITATION:');

    if (hasCitations) {
      // Content has citation formatting - use as is
      setLocalSynthesis(editedContent);
      setEditableSynthesis(editedContent);

      setIsApiUpdate(false);
      
      // Pass to parent handler to update centralized state
      if (onSummarize) {
        onSummarize(editedContent, references);
      }
    } else {
      // Content doesn't have citations - two options:
      // 1. We could try to re-add citations from the original content (complex)
      // 2. We can treat this as a manual edit that intentionally removed citations
      
      // Option 2 is more respectful of user edits
      setLocalSynthesis(editedContent);
      setEditableSynthesis(editedContent);

      setIsApiUpdate(false);
      
      // Pass to parent handler
      if (onSummarize) {
        onSummarize(editedContent, references);
      }
      
      // Log that citations were modified/removed
      console.log("Citations were modified or removed during editing");
      setProcessingStatus('Changes saved successfully!');
      setTimeout(() => setProcessingStatus(null), 2000);
    }
    setTimeout(() => {
      setIsSaveInitiated(false);
    }, 100);
  };

  // const getContentToDisplay = () => {
  //   // For loading states, show empty content
  //   if (processing || synthesizing || isProcessing) {
  //     return '';
  //   }
    
  //   // When editing, use the editableSynthesis to preserve user changes
  //   if (isEditing) {
  //     return editableSynthesis || '';
  //   }
    
  //   // Otherwise, show the most appropriate content
  //   return editableSynthesis || localSynthesis || synthesis || '';
  // };
  
  const getContentToDisplay = () => {
    // During API updates, prioritize new content from the parent
    if (isApiUpdate) {
      console.log("API update active - prioritizing parent content");
      return synthesis;
    }
    
    // For loading states, show empty content
    if (processing || synthesizing || isProcessing) {
      return '';
    }
    
    // When editing, use the editableSynthesis to preserve user changes
    if (isEditing) {
      return editableSynthesis || '';
    }
    
    // Otherwise, show the most appropriate content
    return editableSynthesis || localSynthesis || synthesis || '';
  };

  return (
    <Box sx={{ mb: 3 }}>
      <Box sx={{ 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'space-between', 
        mb: 2 
      }}>
        <Typography level="title-md">
          1. Literature exploration and synthesis
        </Typography>
        {/* <CompareButton
          visible={showCompareButton}
          onClick={onCompare}
          section="literature"
          disabled={isProcessing}
        /> */}
      </Box>
      
      {/* Literature Search Button */}
      {allowLiteratureSearch && (
      <Box sx={{ display: 'flex', mb: 2 }}>
        <Button
          variant="outlined"
          color="primary"
          startDecorator={<SearchIcon />}
          onClick={() => setDrawerOpen(true)}
          disabled={isProcessing}
          sx={{ width: '100%', justifyContent: 'flex-start', py: 1.5 }}
        >
          {selectedPapers.length > 0 
            ? `${selectedPapers.length} papers selected - Click to edit selection` 
            : "Search for academic papers..."}
        </Button>
      </Box>
      )}
      
      {error && (
        <Alert color="danger" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      
      {processingStatus && !isProcessing && (
        <Alert 
          color="primary" 
          sx={{ mb: 2 }}
        >
          {processingStatus}
        </Alert>
      )}
      
      {/* Search Results Drawer - Now contains all search/selection functionality */}
      <SearchResultsDrawer 
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        searchResults={searchResults}
        selectedPapers={selectedPapers}
        onTogglePaper={togglePaperSelection}
        onSearch={handleSearch}
        searchQuery={searchQuery}
        setSearchQuery={setSearchQuery}
        loading={loading}
        onProcessPapers={processAndSynthesizePapers}
        processing={processing || synthesizing || isProcessing}
        selectedResearchIdea={selectedResearchIdea}
        onUpdateFullResearch={onUpdateFullResearch}
      />
      
      {/* Synthesis Editor Component - Now using the centralized citation system */}
      <SynthesisEditor
        // key={`editor-${isApiUpdate ? 'api' : 'user'}-${synthesis?.substring(0, 20)}`}
        synthesis={getContentToDisplay()}
        formattedSynthesis={formattedSynthesis} // Pass the formatted version with numerical citations
        isEditing={isEditing}
        setIsEditing={setIsEditing}
        editableSynthesis={editableSynthesis}
        setEditableSynthesis={setEditableSynthesis}
        onSave={handleSaveSynthesis}
        onRevise={handleReviseWithInstruction} // Pass the new revision handler
        onSync={() => onSync && onSync(localSynthesis)}
        processing={processing || synthesizing || isProcessing}
        references={references} // Pass original references
        formattedReferences={formattedReferences} // Pass formatted references with numerical citations
        citationMap={citationMap} // Pass citation mapping
        isApiUpdate={isApiUpdate}
        allowContentEditing={allowContentEditing}
        allowLLMInstructions={allowLLMInstructions}
        allowTextRevise={allowTextRevise} 
        onCreateSnapshot={onCreateSnapshot}
        sectionType="literature" 
        researchIdea={selectedResearchIdea} 
        compareButton={
          showCompareButton ? (
            <CompareButton
              visible={true}
              onClick={onCompare}
              section="literature"
              disabled={isProcessing}
            />
          ) : null
        }
      />
    </Box>
  );
};

export default LiteratureExploration;