import React, { useState, useEffect } from 'react';
import {
  Typography,
  Box,
  Button,
  Stack,
  Divider,
  IconButton,
  Link
} from '@mui/joy';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp';
import { trackDownload, getAnalyticsSummaryAndReset } from './analytics';

const SelectionSidebar = ({
  selectedResearchIdea = '',
  combinedTopic = '',
  confirmedResearchIdea = '',
  selectedArticles = [],
  literatureSynthesis = '',
  references = '',
  citationUrlMap = {},
  numberToCitationMap = {},
  selectedQuestions = [],
  researchGoals = '',
  studyPlan = '',
  currentVariant = 'FULL'
}) => {
  // State for controlling global expansion
  const [isExpanded, setIsExpanded] = useState(true);

  // Parse and format references for better display
  const [formattedReferencesList, setFormattedReferencesList] = useState([]);

  // Process references to maintain the original numbering from the citation mapping
  useEffect(() => {
    if (!references) {
      setFormattedReferencesList([]);
      return;
    }

    // Remove the "References:" header if it exists
    let refsText = references.replace(/^References:/i, '').trim();
    
    // Split into individual reference items
    const refLines = refsText.split('\n').filter(line => line.trim());
    
    // Map of processed references to ensure we keep the numbering consistent
    const processedRefs = [];
    
    // Process each line and preserve the numerical index if it exists
    for (const line of refLines) {
      // Check if line has a numerical index pattern like [1], [2], etc.
      const indexMatch = line.match(/^\[(\d+)\]\s*(.*)/);
      
      if (indexMatch) {
        // If the line already has a numerical index, preserve it
        const index = indexMatch[1];
        // The backend ends references to published papers with their DOI
        const doiMatch = indexMatch[2].match(/^(.*?)\.? (https:\/\/doi\.org\/\S+)$/);
        const content = doiMatch ? doiMatch[1] : indexMatch[2];
        const citationId = numberToCitationMap[index];
        const url = citationId && citationUrlMap[citationId] ? citationUrlMap[citationId] : '';
        processedRefs.push({
          index: parseInt(index, 10),
          content: content.trim(),
          full: line,
          url,
          doiUrl: doiMatch ? doiMatch[2] : ''
        });
      } else {
        // If no numerical index found, log a warning
        console.warn("Reference without numerical index:", line);
        // Add it to the end with a placeholder index (will be fixed in the next step)
        processedRefs.push({
          index: 999, // Placeholder
          content: line.trim(),
          full: line,
          url: ''
        });
      }
    }
    
    // Sort by numerical index to ensure consistent order
    processedRefs.sort((a, b) => a.index - b.index);
    
    // Convert to strings for display
    // const formattedRefs = processedRefs.map(ref => `[${ref.index}] ${ref.content}`);

    console.log("Processing references with:", {
      references: references?.substring(0, 100),
      citationUrlMap,
      numberToCitationMap
    });
    
    setFormattedReferencesList(processedRefs);
  }, [references, citationUrlMap, numberToCitationMap]);

  // Toggle expansion state
  const toggleExpansion = () => {
    setIsExpanded(!isExpanded);
  };

  // Function to handle export with numerical citations
  const handleExport = () => {
    // Create a markdown document with all research components
    // The content is already formatted with numerical citations

    trackDownload();

    const analyticsSection = getAnalyticsSummaryAndReset(currentVariant);

    const markdownContent = `# Research Pipeline Report

    ## Research Topic
    ${selectedResearchIdea || combinedTopic || confirmedResearchIdea || "No research topic selected"}

    ## 1. Literature Synthesis
    ${literatureSynthesis || "No literature synthesis generated"}

    ## 2. Research Goals
    ${researchGoals || "No research goals generated"}

    ## 3. Study Plan
    ${studyPlan || "No study plan generated"}

    ${references}

    ${analyticsSection}
    `;

    // Create a blob and download link
    const blob = new Blob([markdownContent], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${selectedResearchIdea}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <Box>
      <Box sx={{ 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center',
        mb: 2
      }}>
        <Typography level="title-md">
          Output Preview
        </Typography>
        <IconButton 
          size="sm" 
          variant="plain" 
          color="neutral"
          onClick={toggleExpansion}
          aria-label={isExpanded ? "Collapse summary" : "Expand summary"}
        >
          {isExpanded ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}
        </IconButton>
      </Box>
      
      {isExpanded && (
        <>
          {/* References Section */}
          {formattedReferencesList.length > 0 && (
            <Box sx={{ mb: 2 }}>
              <Typography level="title-sm">
                References
              </Typography>
              <Box 
                sx={{ 
                  mt: 1,
                  p: 1, 
                  bgcolor: 'background.level1', 
                  borderRadius: 'sm',
                  maxHeight: '350px',
                  overflow: 'auto'
                }}
              >
                {formattedReferencesList.map((ref, index) => (
                  <Typography 
                    key={index}
                    level="body-sm" 
                    sx={{ 
                      color: 'text.secondary',
                      fontSize: '0.8rem',
                      mb: 0.5,
                      whiteSpace: 'normal',
                      wordBreak: 'break-word'
                    }}
                  >
                    [{ref.index}] {ref.content}
                    {[['DOI', ref.doiUrl], ['PDF', ref.url]].map(([label, href]) => href && (
                      <Link
                        key={label}
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        sx={{ 
                          ml: 1,
                          fontSize: '0.75rem',
                          fontWeight: 'medium',
                          color: 'primary.plainColor',
                          display: 'inline-block'
                        }}
                      >
                        [{label}]
                      </Link>
                    ))}
                  </Typography>
                ))}
              </Box>
            </Box>
          )}
          {/* Research Idea */}
          <Box sx={{ mb: 2 }}>
            <Typography level="title-sm">
              Research Idea
            </Typography>
            <Typography 
              level="body-xs" 
              sx={{ 
                mt: 0, 
                color: 'text.secondary',
                display: '-webkit-box',
                WebkitLineClamp: 3,
                WebkitBoxOrient: 'vertical',
                overflow: 'hidden',
                textOverflow: 'ellipsis'
              }}
              >
              {selectedResearchIdea || combinedTopic || "No research idea selected"}
            </Typography>
          </Box>
          
          {/* Literature Synthesis */}
          <Box sx={{ mb: 2 }}>
            <Typography level="title-sm">
              Literature Synthesis
            </Typography>
            {literatureSynthesis ? (
              <Typography 
                level="body-xs" 
                sx={{ 
                  mt: 0, 
                  color: 'text.secondary',
                  display: '-webkit-box',
                  WebkitLineClamp: 3,
                  WebkitBoxOrient: 'vertical',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis'
                }}
              >
                {literatureSynthesis}
              </Typography>
            ) : (
              <Typography level="body-xs" sx={{ color: 'text.tertiary' }}>
                No synthesis generated yet
              </Typography>
            )}
          </Box>
          
          {/* Research Goals */}
          <Box sx={{ mb: 2 }}>
            <Typography level="title-sm">
              Research Goals
            </Typography>
            {researchGoals ? (
              <Typography 
                level="body-xs" 
                sx={{ 
                  mt: 0, 
                  color: 'text.secondary',
                  display: '-webkit-box',
                  WebkitLineClamp: 3,
                  WebkitBoxOrient: 'vertical',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis'
                }}
              >
                {researchGoals}
              </Typography>
            ) : (
              <Typography level="body-xs" sx={{ color: 'text.tertiary' }}>
                No research goals generated yet
              </Typography>
            )}
          </Box>
          
          {/* Study Plan */}
          <Box sx={{ mb: 2 }}>
            <Typography level="title-sm">
              Study Plan
            </Typography>
            {studyPlan ? (
              <Typography 
                level="body-xs" 
                sx={{ 
                  mt: 0, 
                  color: 'text.secondary',
                  display: '-webkit-box',
                  WebkitLineClamp: 3,
                  WebkitBoxOrient: 'vertical',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis'
                }}
              >
                {studyPlan}
              </Typography>
            ) : (
              <Typography level="body-xs" sx={{ color: 'text.tertiary' }}>
                No study plan generated yet
              </Typography>
            )}
          </Box>
        </>
      )}
      
      <Divider sx={{ my: 2 }} />
      
      {/* Export Options - Always visible */}
      <Stack spacing={1}>
        <Button 
          size="sm" 
          color="primary" 
          variant="soft"
          fullWidth
          onClick={handleExport}
          disabled={!literatureSynthesis && !researchGoals && !studyPlan}
        >
          Download
        </Button>
      </Stack>
    </Box>
  );
};

export default SelectionSidebar;