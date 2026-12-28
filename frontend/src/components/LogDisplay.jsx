import React, { useState, useEffect, useRef } from 'react';
import {
  Box,
  Typography,
  IconButton,
  Sheet,
  List,
  ListItem,
  ListItemContent,
  Chip
} from '@mui/joy';
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';
import { API_URL } from '../api';

const SESSION_ID = Date.now().toString() + Math.random().toString(36).substring(2, 15);

const LogDisplay = () => {
  const [logs, setLogs] = useState([]);
  const [expanded, setExpanded] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [lastPollTime, setLastPollTime] = useState(null);
  const mountTimestamp = useRef(Date.now());
  const logContainerRef = useRef(null);
  const pollingIntervalRef = useRef(null);
  const userHasScrolled = useRef(false);
  const initialExpand = useRef(true);
  
  // Function to clear logs on the server
  const clearLogs = async () => {
    try {
      const response = await fetch(`${API_URL}/api/logs/clear`, {
        method: 'DELETE',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      if (!response.ok) {
        console.warn('Failed to clear logs on server');
      }
    } catch (err) {
      console.warn('Error clearing logs:', err);
    }
  };
  
  // Function to fetch logs
  const fetchLogs = async () => {
    // A forgotten tab would otherwise keep the server running, and costing money
    if (document.hidden) return;
    
    try {
      setLoading(true);
      setError(null);
      
      const response = await fetch(`${API_URL}/api/logs?limit=50`);
      const data = await response.json();
      
      if (response.ok) {
        // Filter logs by timestamp - only keep logs from after this page loaded
        const currentSessionLogs = (data.logs || []).filter(log => {
          // Convert log timestamp to timestamp in milliseconds
          const logTime = new Date(log.timestamp).getTime();
          return logTime >= mountTimestamp.current;
        });
        
        const reversedLogs = [...currentSessionLogs].reverse();
        setLogs(reversedLogs);
        setLastPollTime(new Date());
      } else {
        setError(data.message || 'Failed to fetch logs');
      }
    } catch (err) {
      setError('Error fetching logs');
      console.error('Error fetching logs:', err);
    } finally {
      setLoading(false);
    }
  };
  
  // Initialize polling when component mounts
  useEffect(() => {
    // Clear logs on server when component mounts (page refresh)
    clearLogs();
    
    // Small delay to ensure logs are cleared before fetching
    const timer = setTimeout(() => {
      // Fetch logs immediately
      fetchLogs();
      
      // Set up polling interval
      pollingIntervalRef.current = setInterval(fetchLogs, 5000); // Poll every 5 seconds
    }, 100);
    
    // Clean up interval when component unmounts
    return () => {
      clearTimeout(timer);
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
      }
    };
  }, []);
  
  // Track user scrolling
  useEffect(() => {
    if (!logContainerRef.current) return;
    
    const handleScroll = () => {
      userHasScrolled.current = true;
    };
    
    const container = logContainerRef.current;
    container.addEventListener('scroll', handleScroll);
    
    return () => {
      container.removeEventListener('scroll', handleScroll);
    };
  }, []);
  
  // Handle scrolling only when expanded changes
  useEffect(() => {
    if (expanded) {
      // Only scroll to top on initial expansion
      if (initialExpand.current && logContainerRef.current) {
        logContainerRef.current.scrollTop = 0;
        initialExpand.current = false;
      }
    } else {
      // Reset initialExpand when panel is collapsed
      initialExpand.current = true;
      // Reset the scroll tracking when panel is closed
      userHasScrolled.current = false;
    }
  }, [expanded]);
  
  // Toggle expanded state
  const toggleExpanded = () => {
    setExpanded(!expanded);
  };
  
  // Get the latest log message for the collapsed state
  const getLatestLog = () => {
    if (logs.length === 0) return 'No logs available';
    
    const latest = logs[0];
    return latest.message;
  };
  
  // Get color for log level
  const getLogLevelColor = (level) => {
    switch (level.toUpperCase()) {
      case 'ERROR':
        return 'danger';
      case 'WARNING':
        return 'warning';
      default:
        return 'primary';
    }
  };
  
  return (
    <Box
      sx={{
        position: 'fixed',
        bottom: '12px',
        right: '20px',
        zIndex: 1000,
        width: expanded ? '400px' : 'auto',
        maxWidth: '95vw',
        transition: 'all 0.3s ease',
      }}
    >
      {/* Collapsed state - just show a small preview */}
      {!expanded && (
        <Sheet
          variant="outlined"
          sx={{
            py: 0.5,
            pl: 1,
            pr: 0.5,
            borderRadius: 'xl',
            boxShadow: 'xs',
            display: 'flex',
            alignItems: 'center',
            maxWidth: '300px',
            cursor: 'pointer',
            '&:hover': {
              boxShadow: 'md',
            },
          }}
          onClick={toggleExpanded}
        >
          <Chip
            size="sm"
            color="neutral"
            variant="soft"
            sx={{ mr: 1 }}
          >
            RAG Logs ({logs.length})
          </Chip>
          <Typography
            level="body-xs"
            noWrap
            sx={{
              maxWidth: '200px',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
            }}
          >
            {getLatestLog()}
          </Typography>
          <IconButton
            size="sm"
            variant="plain"
            color="neutral"
            sx={{ ml: 'auto' }}
          >
            <KeyboardArrowUpIcon fontSize="small" />
          </IconButton>
        </Sheet>
      )}
      
      {/* Expanded state - show full log history */}
      {expanded && (
        <Sheet
          variant="outlined"
          sx={{
            p: 0,
            borderRadius: 'md',
            boxShadow: 'md',
            height: '600px',
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          {/* Header */}
          <Box
            sx={{
              p: 1,
              borderBottom: '1px solid',
              borderColor: 'divider',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <Typography level="title-sm">
              System Operation Logs
            </Typography>
            <IconButton
              size="sm"
              variant="plain"
              color="neutral"
              onClick={toggleExpanded}
            >
              <KeyboardArrowDownIcon fontSize="small" />
            </IconButton>
          </Box>
          
          {/* Log content */}
          <List
            ref={logContainerRef}
            sx={{
              flex: 1,
              overflow: 'auto',
              p: 0,
            }}
          >
            {logs.length === 0 ? (
              <ListItem>
                <ListItemContent>
                  <Typography level="body-sm" sx={{ color: 'text.secondary', textAlign: 'center' }}>
                    No logs available
                  </Typography>
                </ListItemContent>
              </ListItem>
            ) : (
              logs.map((log, index) => (
                <ListItem
                  key={index}
                  sx={{
                    py: 0.5,
                    borderBottom: index < logs.length - 1 ? '1px solid' : 'none',
                    borderColor: 'divider',
                  }}
                >
                  <ListItemContent sx={{ px: 1 }}>
                    <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1 }}>
                      <Chip
                        size="sm"
                        color={getLogLevelColor(log.level)}
                        variant="soft"
                        sx={{ fontSize: '0.625rem' }}
                      >
                        {log.level}
                      </Chip>
                      <Box>
                        <Typography level="body-xs" sx={{ color: 'text.tertiary' }}>
                          {new Date(log.timestamp).toLocaleTimeString()}
                        </Typography>
                        <Typography level="body-sm">
                          {log.message}
                        </Typography>
                      </Box>
                    </Box>
                  </ListItemContent>
                </ListItem>
              ))
            )}
          </List>
          
          {/* Footer with last update time */}
          {lastPollTime && (
            <Box
              sx={{
                borderTop: '1px solid',
                borderColor: 'divider',
                p: 0.5,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <Typography level="body-xs" sx={{ color: 'text.tertiary', ml: 1 }}>
                Last updated: {lastPollTime.toLocaleTimeString()}
              </Typography>
              {loading && (
                <Typography level="body-xs" sx={{ color: 'text.tertiary', mr: 1 }}>
                  Updating...
                </Typography>
              )}
            </Box>
          )}
        </Sheet>
      )}
    </Box>
  );
};

export default LogDisplay;