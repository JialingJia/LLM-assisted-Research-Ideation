import React, { useState, useEffect } from 'react';
import {
  Typography,
  Box,
  Button,
  Checkbox,
  Stack,
  Link,
  Drawer,
  IconButton,
  Input,
  CircularProgress,
  FormControl,
  FormLabel,
  Switch,
  Select,
  Option,
  Chip,
  Tooltip
} from '@mui/joy';
import CloseIcon from '@mui/icons-material/Close';
import SearchIcon from '@mui/icons-material/Search';
import SortIcon from '@mui/icons-material/Sort';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import { trackNewPapers, trackSearchQuery, trackProcessSynthesis } from './analytics';

const SearchResultsDrawer = ({ 
  open, 
  onClose, 
  searchResults, 
  selectedPapers, 
  onTogglePaper,
  onSearch,
  searchQuery,
  setSearchQuery,
  loading,
  onProcessPapers,
  onGenerateDirect,
  processing,
  synthesizing,
  selectedResearchIdea,
  onUpdateFullResearch
}) => {
  // State to track if the selected papers section is expanded
  const [isExpanded, setIsExpanded] = useState(false);
  
  // State for filters and sorting
  const [showPdfOnly, setShowPdfOnly] = useState(false);
  const [sortOrder, setSortOrder] = useState('relevance');
  const [filteredResults, setFilteredResults] = useState([]);

  // Handle link click to prevent paper selection
  const handleLinkClick = (e) => {
    e.stopPropagation(); // Prevent the click from triggering the parent onClick
  };

  // Handle search when Enter key is pressed
  const handleKeyPress = (e) => {
    if (e.key === 'Enter') {
      trackSearchQuery();
      onSearch(searchQuery);
    }
  };

  // Toggle the expanded state of selected papers section
  const toggleExpanded = () => {
    setIsExpanded(!isExpanded);
  };

  // Toggle PDF only filter
  const togglePdfOnly = () => {
    setShowPdfOnly(!showPdfOnly);
  };

  // Filter and sort search results whenever the filters change
  useEffect(() => {
    let results = [...searchResults];
    
    // Apply PDF filter if enabled
    if (showPdfOnly) {
      results = results.filter(paper => paper.URL && paper.URL.trim() !== '');
    }
    
    // Apply sorting
    if (sortOrder === 'newest') {
      // Sort by year in descending order (newest first)
      results.sort((a, b) => {
        const yearA = parseInt(a.Year) || 0;
        const yearB = parseInt(b.Year) || 0;
        return yearB - yearA;
      });
    } else if (sortOrder === 'oldest') {
      // Sort by year in ascending order (oldest first)
      results.sort((a, b) => {
        const yearA = parseInt(a.Year) || 0;
        const yearB = parseInt(b.Year) || 0;
        return yearA - yearB;
      });
    } else if (sortOrder === 'most-cited') {
      // Sort by citation count in descending order
      results.sort((a, b) => {
        const citationsA = parseInt(a.Citations) || 0;
        const citationsB = parseInt(b.Citations) || 0;
        return citationsB - citationsA;
      });
    }
    // If sortOrder is 'relevance', we keep the original order
    
    setFilteredResults(results);
  }, [searchResults, showPdfOnly, sortOrder]);

  // Wrap trackers into the process paper action
  const handleProcessPapers = () => {
    // Track the papers using the new analytics function
    trackNewPapers(selectedPapers);

    // Call the original function
    onProcessPapers();
  };

  // Initialize filtered results when search results change
  useEffect(() => {
    setFilteredResults(searchResults);
  }, [searchResults]);

  return (
    <Drawer
      size="sm"
      variant="outlined"
      open={open}
      onClose={onClose}
      anchor="left"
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
      {/* Header with title and close button */}
      <Box sx={{ 
        p: 2, 
        borderBottom: '1px solid', 
        borderColor: 'divider',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between'
      }}>
        <Typography level="title-lg">Literature Search</Typography>
        <IconButton onClick={onClose} variant="plain" color="neutral">
          <CloseIcon />
        </IconButton>
      </Box>
      
      {/* Search Box */}
      <Box sx={{ p: 1, borderBottom: '1px solid', borderColor: 'divider' }}>
        <Box sx={{ display: 'flex', mb: 1 }}>
          <Input
            placeholder="Search for academic papers..."
            sx={{ flex: 1, mr: 1 }}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyPress={handleKeyPress}
            startDecorator={<SearchIcon />}
          />
          <Button 
            variant="solid" 
            color="primary"
            onClick={() => {
              trackSearchQuery();
              onSearch(searchQuery);
            }}
            disabled={loading || !searchQuery.trim()}
          >
            {loading ? <CircularProgress size="sm" /> : 'Search'}
          </Button>
        </Box>
        {/* <Typography level="body-sm">
          Enter keywords or research topic to find relevant papers
        </Typography> */}
      </Box>
      
      {/* Selected Papers Section - Now Collapsible */}
      <Box sx={{ p: 2, borderBottom: '1px solid', borderColor: 'divider' }}>
        {/* Clickable header for expanding/collapsing */}
        <Box 
          sx={{ 
            display: 'flex', 
            alignItems: 'center', 
            justifyContent: 'space-between',
            cursor: 'pointer',
            mb: 1
          }}
          onClick={toggleExpanded}
        >
          <Typography level="title-sm">
            Selected papers ({selectedPapers.length})
          </Typography>
          <IconButton 
            size="sm" 
            variant="plain" 
            color="neutral"
            sx={{ ml: 1 }}
          >
            {isExpanded ? <ExpandLessIcon /> : <ExpandMoreIcon />}
          </IconButton>
        </Box>
        
        {/* Collapsible content */}
        {isExpanded && (
          <>
            {selectedPapers.length > 0 ? (
              <Box 
                sx={{ 
                  maxHeight: '150px', 
                  overflow: 'auto',
                  mb: 2,
                  border: '1px solid',
                  borderColor: 'primary.outlinedBorder',
                  borderRadius: 'sm',
                  p: 1,
                  bgcolor: 'primary.softBg'
                }}
              >
                {selectedPapers.map((paper, index) => (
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
                          onClick={handleLinkClick}
                        >
                          [PDF]
                        </Link>
                      )}
                    </Typography>
                    <Button 
                      size="sm" 
                      variant="plain" 
                      color="danger" 
                      onClick={() => onTogglePaper(paper)}
                      sx={{ p: '2px 4px', minWidth: 'auto' }}
                    >
                      ✕
                    </Button>
                  </Box>
                ))}
              </Box>
            ) : (
              <Typography level="body-sm" sx={{ mb: 2, color: 'text.secondary' }}>
                No papers selected. Search and select papers to begin.
              </Typography>
            )}
          </>
        )}
        
        {/* Action Button - Always visible */}
        <Stack
        direction='row'
        spacing={1}
        sx={{
          justifyContent: "space-between",
          alignItems: "center"
        }}>
          <Button 
            size="sm" 
            variant="solid" 
            color="primary" 
            sx={{width:"100%"}}
            onClick={handleProcessPapers}
            disabled={processing || synthesizing || selectedPapers.length === 0}
            startDecorator={processing || synthesizing ? <CircularProgress size="sm" /> : null}
          >
            {processing || synthesizing ? 'Processing...' : 'Synthesize literature only'}
          </Button>
          <Button 
            size="sm" 
            variant="solid" 
            color="success"
            sx={{width:"100%"}}
            onClick={() => {
              // Track the papers using the new analytics function
              trackNewPapers(selectedPapers);
              
              // Call the original function
              onUpdateFullResearch(selectedPapers);
            }}
            disabled={processing || synthesizing || selectedPapers.length === 0}
            startDecorator={(processing || synthesizing) ? <CircularProgress size="sm" /> : null}
          >
            {processing || synthesizing ? 'Processing...' : 'Generate full proposal'}
          </Button>
        </Stack>
      </Box>
      
      {/* Search Results Section with integrated filters */}
      <Box 
        sx={{ 
          px: 2, 
          py: 1.5, 
          borderBottom: '1px solid', 
          borderColor: 'divider',
          display: 'flex', 
          justifyContent: 'space-between', 
          alignItems: 'center' 
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center' }}>
          <Typography level="title-sm" sx={{ mr: 1 }}>
            Search Results {filteredResults.length > 0 && `(${filteredResults.length}${filteredResults.length !== searchResults.length ? '/' + searchResults.length : ''})`}
          </Typography>
        </Box>
        
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          {/* PDF Only Filter */}
          <Tooltip title="Show only papers with PDF available">
            <Chip
              variant={showPdfOnly ? "solid" : "outlined"}
              color={showPdfOnly ? "primary" : "neutral"}
              size="sm"
              startDecorator={<PictureAsPdfIcon fontSize="small" />}
              onClick={togglePdfOnly}
              sx={{ cursor: 'pointer' }}
            >
              PDF Only
            </Chip>
          </Tooltip>
          
          {/* Sort Order Selector */}
          <Select 
            value={sortOrder}
            onChange={(e, newValue) => setSortOrder(newValue)}
            size="sm"
            variant="outlined"
            sx={{ minWidth: '120px' }}
            startDecorator={<SortIcon fontSize="small" />}
          >
            <Option value="relevance">Relevance</Option>
            <Option value="newest">Newest</Option>
            <Option value="oldest">Oldest</Option>
            <Option value="most-cited">Most cited</Option>
          </Select>
        </Box>
      </Box>
      
      {/* Search Results List */}
      <Box sx={{ 
        flex: 1,
        overflow: 'auto',
        display: 'flex',
        flexDirection: 'column'
      }}>
        {filteredResults.length > 0 ? (
          filteredResults.map((paper, index) => (
            <Box 
              key={index} 
              sx={{ 
                p: 2, 
                borderBottom: '1px solid',
                borderColor: 'divider',
                display: 'flex',
                alignItems: 'flex-start',
                '&:hover': {
                  bgcolor: 'action.hover',
                },
              }}
            >
              <Box 
                sx={{ 
                  flex: 1, 
                  mr: 2, 
                  cursor: 'pointer' 
                }} 
                onClick={() => onTogglePaper(paper)}
              >
                <Typography level="title-sm">{paper.Title}</Typography>
                <Typography level="body-xs">{paper.Authors} ({paper.Year})</Typography>
                {paper.Citations > 0 && (
                  <Typography level="body-xs">Citations: {paper.Citations}</Typography>
                )}
                {paper.Venue && (
                  <Typography level="body-xs">Venue: {paper.Venue}</Typography>
                )}
                  <Typography level="body-xs">    
                    URL: {paper.URL ? (
                      <Link 
                        href={paper.URL} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        onClick={handleLinkClick}
                      >
                      {paper.URL.length > 40 ? paper.URL.substring(0, 40) + '...' : paper.URL}
                      </Link>
                    ) : (
                      "No PDF available, will use abstract only"
                    )}
                  </Typography>
                {paper.source && (
                  <Typography level="body-xs">Source: {paper.source}</Typography>
                )}
                {paper.Abstract && (
                  <Box sx={{ mt: 1 }}>
                    <Typography level="body-xs" sx={{ 
                      display: '-webkit-box',
                      WebkitLineClamp: 3,
                      WebkitBoxOrient: 'vertical',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis'
                    }}>
                      {paper.Abstract}
                    </Typography>
                  </Box>
                )}
              </Box>
              <Checkbox
                checked={selectedPapers.some(p => p.Title === paper.Title)}
                onChange={() => onTogglePaper(paper)}
              />
            </Box>
          ))
        ) : searchResults.length > 0 ? (
          <Box
            sx={{
              p: 4,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flex: 1
            }}
          >
            <Typography level="body-sm" textAlign="center" color="text.secondary">
              No papers match your current filters. Try adjusting your filters.
            </Typography>
          </Box>
        ) : (
          <Box
            sx={{
              p: 4,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flex: 1
            }}
          >
            <Typography level="body-sm" textAlign="center" color="text.secondary">
              {loading ? 'Searching...' : 'No papers found. Try a different search query.'}
            </Typography>
          </Box>
        )}
      </Box>
    </Drawer>
  );
};

export default SearchResultsDrawer;