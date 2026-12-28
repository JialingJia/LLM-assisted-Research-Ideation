import React, { useState, useEffect, useRef } from 'react';
import {
  CssVarsProvider,
  Sheet,
  Typography,
  Button,
  Box,
  Textarea,
  Stack,
  Divider,
  CircularProgress,
  Alert
} from '@mui/joy';

import LiteratureExploration from './components/LiteratureExploration';
import ResearchGoals from './components/ResearchGoals';
import StudyPlan from './components/StudyPlan';
import ResearchIdeasSelector from './components/ResearchIdeasSelector';
import SelectionSidebar from './components/SelectionSidebar';
import CriteriaSidebar from './components/CriteriaSidebar';
import VariantSelector from './components/VariantSelector';
import { VARIANTS, getFeatureFlagsForVariant } from './components/variants';
import { trackPapersSelected, trackTotalPapersSelected, trackSeedIdeas, trackPipelineRun } from './components/analytics';
import IdeaIcon from '@mui/icons-material/TipsAndUpdates';
import ComparisonModal from './components/ComparisonModal';
import LogDisplay from './components/LogDisplay';
import ColorModeToggle from './components/ColorModeToggle';
import theme, { embeddedSurface } from './theme';
import Logo from '../public/icon.svg'

// Set backend API
const API_URL = import.meta.env.VITE_API_URL || 'https://llm-assisted-ri-backend.up.railway.app';
console.log('Using API URL:', API_URL)
// console.log('Using API URL-develop:', import.meta.env.VITE_API_URL)

function App() {
  const [researchScope, setResearchScope] = useState('');
  const [selectedArticles, setSelectedArticles] = useState([1, 2, 4]); // Pre-selected items for demo
  const [selectedQuestions, setSelectedQuestions] = useState([1, 2]); // Pre-selected items for demo
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [researchIdeas, setResearchIdeas] = useState([]);
  const [combinedTopic, setCombinedTopic] = useState('');
  const [selectedResearchIdea, setSelectedResearchIdea] = useState('');
  const [literatureSynthesis, setLiteratureSynthesis] = useState('');
  const [references, setReferences] = useState('');
  const [allReferences, setAllReferences] = useState(''); // State for all combined references
  const [showIdeasPanel, setShowIdeasPanel] = useState(true);
  const [confirmedResearchIdea, setConfirmedResearchIdea] = useState('');
  const [researchGoals, setResearchGoals] = useState('');
  const [studyPlan, setStudyPlan] = useState('');
  const [isPipelineRunning, setIsPipelineRunning] = useState(false);
  const prevAllReferences = useRef('');
  const [evaluationCriteria, setEvaluationCriteria] = useState([]);
  const [currentVariant, setCurrentVariant] = useState(VARIANTS.FULL);
  const [processingStatus, setProcessingStatus] = useState(null);
  const [citationUrlMap, setCitationUrlMap] = useState({});
  const [numberToCitationMap, setNumberToCitationMap] = useState({});

  const [processedResearchIdea, setProcessedResearchIdea] = useState('');
  const lastProcessedIdeaRef = useRef('');


  // Version comparison state
  // const [previousVersion, setPreviousVersion] = useState(null);
  // Section-specific states:
  const [previousLiterature, setPreviousLiterature] = useState(null);
  const [previousGoals, setPreviousGoals] = useState(null);
  const [previousPlan, setPreviousPlan] = useState(null);
  const [previousIdea, setPreviousIdea] = useState(null);
  const [hasLiteratureHistory, setHasLiteratureHistory] = useState(false);
  const [hasGoalsHistory, setHasGoalsHistory] = useState(false);
  const [hasPlanHistory, setHasPlanHistory] = useState(false);
  const [hasIdeaHistory, setHasIdeaHistory] = useState(false);


  const [showCompareButtons, setShowCompareButtons] = useState(false);
  const [comparisonModalOpen, setComparisonModalOpen] = useState(false);
  const [triggeredSection, setTriggeredSection] = useState(null);

  // Auto-refresh when user change version
  useEffect(() => {
    // Check if there's a variant specified in the URL when the component mounts
    const url = new URL(window.location);
    const variantParam = url.searchParams.get('variant');
    if (variantParam && Object.values(VARIANTS).includes(variantParam) && variantParam !== currentVariant) {
      setCurrentVariant(variantParam);
      setFeatureFlags(getFeatureFlagsForVariant(variantParam));
    }
  }, []);

  // Function to capture current research state as a snapshot
  // const captureCurrentVersion = () => {
  //   const currentSnapshot = {
  //     // Store raw content for reversion (what the state actually contains)
  //     raw: {
  //       researchIdea: lastProcessedIdeaRef.current,
  //       literatureSynthesis: literatureSynthesis || '',
  //       researchGoals: researchGoals || '',
  //       studyPlan: studyPlan || '',
  //       references: allReferences || ''
  //     },
  //     // Store formatted content for display (what users see)
  //     formatted: {
  //       researchIdea: lastProcessedIdeaRef.current,
  //       literatureSynthesis: formattedContents.literature || '',
  //       researchGoals: formattedContents.goals || '',
  //       studyPlan: formattedContents.plan || '',
  //       references: formattedContents.references || ''
  //     },
  //     timestamp: new Date()
  //   };
    
  //   console.log('Capturing version snapshot:', {
  //     lastProcessedIdea: lastProcessedIdeaRef.current,
  //     currentConfirmedIdea: confirmedResearchIdea,
  //     currentProcessedIdea: processedResearchIdea
  //   });
    
  //   return currentSnapshot;
  // };

  // Function to capture current research state as a snapshot for each section
  const captureLiteratureVersion = () => {
    return {
      raw: {
        literatureSynthesis: literatureSynthesis || ''
      },
      formatted: {
        literatureSynthesis: formattedContents.literature || ''
      },
      timestamp: new Date()
    };
  };

  const captureGoalsVersion = () => {
    return {
      raw: {
        researchGoals: researchGoals || ''
      },
      formatted: {
        researchGoals: formattedContents.goals || ''
      },
      timestamp: new Date()
    };
  };

  const capturePlanVersion = () => {
    return {
      raw: {
        studyPlan: studyPlan || ''
      },
      formatted: {
        studyPlan: formattedContents.plan || ''
      },
      timestamp: new Date()
    };
  };

  const captureIdeaVersion = () => {
    return {
      raw: {
        researchIdea: lastProcessedIdeaRef.current || ''
      },
      formatted: {
        researchIdea: lastProcessedIdeaRef.current || ''
      },
      timestamp: new Date()
    };
  };

  // Function to save current version before major changes
  // const saveVersionBeforeChange = () => {
  //   const currentSnapshot = captureCurrentVersion();
    
  //   const hasContent = currentSnapshot.raw.researchIdea.trim() || 
  //                     currentSnapshot.raw.literatureSynthesis.trim() || 
  //                     currentSnapshot.raw.researchGoals.trim() || 
  //                     currentSnapshot.raw.studyPlan.trim();
    
  //   if (hasContent) {
  //     console.log('Saving previous version before change:', currentSnapshot);
  //     setPreviousVersion(currentSnapshot);
  //     setShowCompareButtons(true);
  //   } else {
  //     console.log('No meaningful content to save as previous version');
  //   }
  // };

  // Function to save current version before major changes for each section
  const saveLiteratureBeforeChange = () => {
    const currentSnapshot = captureLiteratureVersion();
    if (currentSnapshot.raw.literatureSynthesis.trim()) {
      console.log('Saving previous literature version');
      setPreviousLiterature(currentSnapshot);
      setHasLiteratureHistory(true);
    }
  };

  const saveGoalsBeforeChange = () => {
    const currentSnapshot = captureGoalsVersion();
    if (currentSnapshot.raw.researchGoals.trim()) {
      console.log('Saving previous goals version');
      setPreviousGoals(currentSnapshot);
      setHasGoalsHistory(true);
    }
  };

  const savePlanBeforeChange = () => {
    const currentSnapshot = capturePlanVersion();
    if (currentSnapshot.raw.studyPlan.trim()) {
      console.log('Saving previous plan version');
      setPreviousPlan(currentSnapshot);
      setHasPlanHistory(true);
    }
  };

  const saveIdeaBeforeChange = () => {
    const currentSnapshot = captureIdeaVersion();
    if (currentSnapshot.raw.researchIdea.trim()) {
      console.log('Saving previous idea version');
      setPreviousIdea(currentSnapshot);
      setHasIdeaHistory(true);
    }
  };

  // Create a convenience function to save all sections
  const saveAllSectionsBeforeChange = () => {
    saveLiteratureBeforeChange();
    saveGoalsBeforeChange();
    savePlanBeforeChange();
    saveIdeaBeforeChange();
  };

  // Handle updating URL mapping from any source
  const handleUpdateUrlMapping = (newUrlMapping) => {
    if (!newUrlMapping || Object.keys(newUrlMapping).length === 0) return;
    
    setCitationUrlMap(prevMap => ({
      ...prevMap,
      ...newUrlMapping
    }));

    // console.log("Before update citationUrlMap:", prevMap);
    console.log('Updated URL mapping:', newUrlMapping);
  };

  // Snapshot function for individual component
  // const handleCreateSnapshot = () => {
  //   console.log('Creating snapshot before component-level action');
  //   saveVersionBeforeChange();
  // };
  const handleCreateSnapshotForSection = (section) => {
    console.log(`Creating snapshot for ${section} section`);
    switch (section) {
      case 'literature':
        saveLiteratureBeforeChange();
        break;
      case 'goals':
        saveGoalsBeforeChange();
        break;
      case 'plan':
        savePlanBeforeChange();
        break;
      case 'idea':
        saveIdeaBeforeChange();
        break;
      default:
        console.warn(`Unknown section: ${section}`);
    }
  };

  // Handle version revert:
  const handleVersionRevert = (sectionsToRevert) => {
    // if (!previousVersion) {
    //   console.warn('No previous version available for reversion');
    //   setError('No previous version available for comparison');
    //   return;
    // }
    // Check if we have any previous versions
    const hasPreviousVersions = previousIdea || previousLiterature || previousGoals || previousPlan;
    
    if (!hasPreviousVersions) {
      console.warn('No previous versions available for reversion');
      setError('No previous versions available for comparison');
      return;
    }
    
    // console.log('Reverting sections:', sectionsToRevert, 'from version:', previousVersion.timestamp);
    // Get the appropriate previous version based on triggered section
    // const previousVersionToUse = 
    //   triggeredSection === "literature" ? previousLiterature :
    //   triggeredSection === "goals" ? previousGoals :
    //   triggeredSection === "plan" ? previousPlan :
    //   triggeredSection === "idea" ? previousIdea : null;
    
    // if (!previousVersionToUse) {
    //   console.warn('No previous version available for reversion');
    //   setError('No previous version available for comparison');
    //   return;
    // }
    
    // console.log('Reverting section:', triggeredSection, 'from version:', previousVersionToUse.timestamp);
    
    // sectionsToRevert.forEach(sectionId => {
    //   switch (sectionId) {
    //     case 'idea':
    //       if (previousVersion.raw.researchIdea !== undefined) {
    //         setConfirmedResearchIdea(previousVersion.raw.researchIdea);
    //         setResearchScope(previousVersion.raw.researchIdea);
    //         console.log('Reverted research idea');
    //       }
    //       break;
    //     case 'literature':
    //       if (previousVersion.raw.literatureSynthesis !== undefined) {
    //         setLiteratureSynthesis(previousVersion.raw.literatureSynthesis);
    //         console.log('Reverted literature synthesis');
    //       }
    //       break;
    //     case 'goals':
    //       if (previousVersion.raw.researchGoals !== undefined) {
    //         setResearchGoals(previousVersion.raw.researchGoals);
    //         console.log('Reverted research goals');
    //       }
    //       break;
    //     case 'plan':
    //       if (previousVersion.raw.studyPlan !== undefined) {
    //         setStudyPlan(previousVersion.raw.studyPlan);
    //         console.log('Reverted study plan');
    //       }
    //       break;
    //     default:
    //       console.warn('Unknown section for reversion:', sectionId);
    //   }
    // });
    
    // if (sectionsToRevert.length > 0 && previousVersion.raw.references) {
    //   setAllReferences(previousVersion.raw.references);
    //   setReferences(previousVersion.raw.references);
    //   console.log('Reverted references');
    // }
    
    // switch (triggeredSection) {
    //   case 'idea':
    //     if (previousVersionToUse.raw.researchIdea !== undefined) {
    //       setConfirmedResearchIdea(previousVersionToUse.raw.researchIdea);
    //       setResearchScope(previousVersionToUse.raw.researchIdea);
    //       console.log('Reverted research idea');
    //     }
    //     break;
    //   case 'literature':
    //     if (previousVersionToUse.raw.literatureSynthesis !== undefined) {
    //       setLiteratureSynthesis(previousVersionToUse.raw.literatureSynthesis);
    //       console.log('Reverted literature synthesis');
    //     }
    //     break;
    //   case 'goals':
    //     if (previousVersionToUse.raw.researchGoals !== undefined) {
    //       setResearchGoals(previousVersionToUse.raw.researchGoals);
    //       console.log('Reverted research goals');
    //     }
    //     break;
    //   case 'plan':
    //     if (previousVersionToUse.raw.studyPlan !== undefined) {
    //       setStudyPlan(previousVersionToUse.raw.studyPlan);
    //       console.log('Reverted study plan');
    //     }
    //     break;
    //   default:
    //     console.warn('Unknown section for reversion:', triggeredSection);
    // }

      // Process each section to revert
    sectionsToRevert.forEach(sectionId => {
      switch (sectionId) {
        case 'idea':
          if (previousIdea?.raw?.researchIdea) {
            setConfirmedResearchIdea(previousIdea.raw.researchIdea);
            setResearchScope(previousIdea.raw.researchIdea);
            console.log('Reverted research idea');
          }
          break;
        case 'literature':
          if (previousLiterature?.raw?.literatureSynthesis) {
            setLiteratureSynthesis(previousLiterature.raw.literatureSynthesis);
            console.log('Reverted literature synthesis');
          }
          break;
        case 'goals':
          if (previousGoals?.raw?.researchGoals) {
            setResearchGoals(previousGoals.raw.researchGoals);
            console.log('Reverted research goals');
          }
          break;
        case 'plan':
          if (previousPlan?.raw?.studyPlan) {
            setStudyPlan(previousPlan.raw.studyPlan);
            console.log('Reverted study plan');
          }
          break;
        default:
          console.warn('Unknown section for reversion:', sectionId);
      }
    });
  
    // Handle references if any section had them
    const previousReferences = 
      previousLiterature?.raw?.references || 
      previousGoals?.raw?.references || 
      previousPlan?.raw?.references;
      
    if (sectionsToRevert.length > 0 && previousReferences) {
      setAllReferences(previousReferences);
      setReferences(previousReferences);
      console.log('Reverted references');
    }

    // Close modal after reversion
    setComparisonModalOpen(false);
    setTriggeredSection(null);
    
    console.log('Version reversion completed - previous version preserved for future comparison');
  };

  // Add a function to manually clear the previous version if needed
  // const clearPreviousVersion = () => {
  //   setPreviousVersion(null);
  //   console.log('Previous version cleared manually');
  // };

  // Update handleOpenComparison to always allow opening (even with no previous version)
  const handleOpenComparison = (section) => {
    console.log('Opening comparison for section:', section);
    // console.log('Previous version available:', !!previousVersion);

    // Check if the specific section has a history
    // const hasHistory = 
    //   (section === 'literature' && hasLiteratureHistory) ||
    //   (section === 'goals' && hasGoalsHistory) ||
    //   (section === 'plan' && hasPlanHistory) ||
    //   (section === 'idea' && hasIdeaHistory);
    
    // console.log('Previous version available:', hasHistory);

    // Check if the specific section has a history
    let hasHistory = false;
    
    switch (section) {
      case 'literature':
        hasHistory = !!previousLiterature;
        break;
      case 'goals':
        hasHistory = !!previousGoals;
        break;
      case 'plan':
        hasHistory = !!previousPlan;
        break;
      case 'idea':
        hasHistory = !!previousIdea;
        break;
    }
    
    console.log('Previous version available for this section:', hasHistory);
    
    // Always open the modal - let the modal handle the "no previous version" case
    setTriggeredSection(section);
    setComparisonModalOpen(true);
  };

  const handleCloseComparison = () => {
    setComparisonModalOpen(false);
    setTriggeredSection(null);
  };

  // State for feature flags derived from variant
  const [featureFlags, setFeatureFlags] = useState(
    getFeatureFlagsForVariant(VARIANTS.FULL)
  );

  // Update feature flags when variant changes
  useEffect(() => {
    setFeatureFlags(getFeatureFlagsForVariant(currentVariant));
  }, [currentVariant]);

  // Handler for variant changes
  const handleVariantChange = (newVariant) => {
    // setCurrentVariant(newVariant);
    // Set the variant in URL search params
    const url = new URL(window.location);
    url.searchParams.set('variant', newVariant);
    window.history.pushState({}, '', url);
    
    // Refresh the page
    window.location.reload();
  };
  
  // Simplified citation management state variables
  const [citationMap, setCitationMap] = useState({});
  const [formattedContents, setFormattedContents] = useState({
    literature: '',
    goals: '',
    plan: '',
    references: ''
  });

  // Toggle article selection
  const toggleArticle = (articleId) => {
    if (selectedArticles.includes(articleId)) {
      setSelectedArticles(selectedArticles.filter(id => id !== articleId));
    } else {
      setSelectedArticles([...selectedArticles, articleId]);
    }
  };

  // Toggle research question selection
  const toggleQuestion = (questionId) => {
    if (selectedQuestions.includes(questionId)) {
      setSelectedQuestions(selectedQuestions.filter(id => id !== questionId));
    } else {
      setSelectedQuestions([...selectedQuestions, questionId]);
    }
  };

  // Extract references from content
  const extractReferences = (content) => {
    if (!content) return '';
    
    // Look for a "References:" section at the end of the content
    const refsMatch = content.match(/References:\s*([\s\S]*?)$/i);
    return refsMatch ? refsMatch[1].trim() : '';
  };

  // Remove references section from content
  const removeReferencesSection = (content) => {
    if (!content) return '';
    return content.replace(/References:[\s\S]*$/i, '').trim();
  };

  // Extract all references from API response
  const extractAllReferencesFromResponse = (data) => {
    if (!data) return { refsText: '', refIds: [] };
    
    // Extract sections from API response
    const sections = [];
    if (data.literature) sections.push(data.literature);
    if (data.research_goals) sections.push(data.research_goals);
    if (data.study_plan) sections.push(data.study_plan);
    
    // Use a Map to track unique references by their ID
    const uniqueRefs = new Map();
    
    // Process each content section to extract references
    for (const section of sections) {
      // Find the References section
      const refsMatch = section.match(/References:\s*([\s\S]*?)$/i);
      if (!refsMatch) continue;
      
      // Process each reference line
      const refLines = refsMatch[1].trim().split('\n');
      
      for (const line of refLines) {
        if (!line.trim()) continue;
        
        // Extract citation ID
        const match = line.match(/^\[([^\]]+)\](.*)/);
        if (match) {
          const id = match[1].trim();
          // Only add if not already in the map
          if (!uniqueRefs.has(id)) {
            uniqueRefs.set(id, line);
          }
        }
      }
    }
    
    // Get the list of reference IDs
    const refIds = Array.from(uniqueRefs.keys());
    
    // Combine all unique references into a string
    const refsText = Array.from(uniqueRefs.values()).join('\n');
    return { refsText: refsText ? `References:\n${refsText}` : '', refIds };
  };

  // Merge existing references with new references
  const mergeReferences = (existingRefs, newRefs) => {
    if (!existingRefs && !newRefs) return '';
    if (!existingRefs) return newRefs;
    if (!newRefs) return existingRefs;
    
    // Clean reference strings to remove the "References:" header
    const cleanExistingRefs = existingRefs.replace(/^References:/i, '').trim();
    const cleanNewRefs = newRefs.replace(/^References:/i, '').trim();
    
    // Split into lines and filter out empty lines
    const existingLines = cleanExistingRefs.split('\n').filter(line => line.trim());
    const newLines = cleanNewRefs.split('\n').filter(line => line.trim());
    
    // Extract reference IDs from each line for comparison
    const existingRefMap = new Map();
    
    for (const line of existingLines) {
      const match = line.match(/^\[([^\]]+)\]/);
      if (match) {
        const id = match[1].trim();
        existingRefMap.set(id, line);
      } else {
        // Handle malformed reference lines (without ID)
        console.warn('Malformed reference line found:', line);
      }
    }
    
    // Process new references, adding only those that don't already exist
    for (const line of newLines) {
      const match = line.match(/^\[([^\]]+)\]/);
      if (match) {
        const id = match[1].trim();
        if (!existingRefMap.has(id)) {
          existingRefMap.set(id, line);
        }
      } else {
        // Handle malformed reference lines (without ID)
        console.warn('Malformed reference line found:', line);
      }
    }
    
    // Convert map back to array of lines
    const mergedLines = Array.from(existingRefMap.values());
    
    // Reconstruct the references section
    return `References:\n${mergedLines.join('\n')}`;
  };

  // Updated citation mapping function that only maps citations with corresponding references
  const createCitationMap = (content, refIds) => {
    if (!content || !refIds || refIds.length === 0) {
      return {};
    }
    
    const mapping = {};
    
    // Map refIds to numerical indices
    const idToNumber = {};
    refIds.forEach((id, index) => {
      idToNumber[id] = index + 1;
    });
    
    console.log('Reference IDs to number mapping:', idToNumber);
    
    // Find all individual citations and map only those with corresponding references
    const singleCitationRegex = /\[CITATION:\s*([^\];\s]+)\]/g;
    let match;
    
    // Clone the content to avoid modifying regex lastIndex
    const contentClone = content.toString();
    
    while ((match = singleCitationRegex.exec(contentClone)) !== null) {
      const id = match[1].trim();
      const fullCitation = match[0];
      
      // Only map if reference exists
      if (refIds.includes(id)) {
        mapping[fullCitation] = `[${idToNumber[id]}]`;
      } else {
        console.warn(`Citation found without reference: ${id}`);
        // Option 1: Remove citation (replace with nothing)
        mapping[fullCitation] = '';
        
        // Option 2: Replace with indicator (uncomment to use)
        // mapping[fullCitation] = '[?]';
      }
    }
    
    // Handle adjacent citations
    const adjacentCitationRegex = /\[CITATION:[^\]]+\]\[CITATION:[^\]]+\]/g;
    let adjacentMatch;
    
    while ((adjacentMatch = adjacentCitationRegex.exec(contentClone)) !== null) {
      const fullAdjacentStr = adjacentMatch[0];
      
      // Skip if we've already mapped this exact format
      if (mapping[fullAdjacentStr]) continue;
      
      // Extract individual citation parts
      const adjParts = fullAdjacentStr.match(/\[CITATION:[^\]]+\]/g);
      
      if (adjParts && adjParts.length > 0) {
        // Get numerical replacements for each part
        const numParts = [];
        
        for (const part of adjParts) {
          // Extract ID
          const idMatch = part.match(/\[CITATION:\s*([^\]\s;]+)\]/);
          if (idMatch) {
            const id = idMatch[1];
            if (refIds.includes(id)) {
              numParts.push(idToNumber[id]);
            }
          }
        }
        
        if (numParts.length > 0) {
          mapping[fullAdjacentStr] = `[${numParts.join(', ')}]`;
        } else {
          // No valid references found in this adjacent group
          mapping[fullAdjacentStr] = '';
        }
      }
    }
    
    // Handle citation groups with semicolons
    const groupCitationRegex = /\[CITATION:[^]]*;[^]]*\]/g;
    let groupMatch;
    
    while ((groupMatch = groupCitationRegex.exec(contentClone)) !== null) {
      const fullGroup = groupMatch[0];
      
      // Skip if we've already mapped this exact format
      if (mapping[fullGroup]) continue;
      
      // Extract all IDs from this group
      const groupIdRegex = /CITATION:\s*([^;\]\s]+)/g;
      const groupIds = [];
      let groupIdMatch;
      
      // Clone to avoid modifying regex lastIndex
      const groupClone = fullGroup.toString();
      
      while ((groupIdMatch = groupIdRegex.exec(groupClone)) !== null) {
        const id = groupIdMatch[1].trim();
        if (refIds.includes(id)) {
          groupIds.push(id);
        }
      }
      
      if (groupIds.length > 0) {
        const nums = groupIds.map(id => idToNumber[id]);
        mapping[fullGroup] = `[${nums.join(', ')}]`;
      } else {
        // No valid references found in this group
        mapping[fullGroup] = '';
      }
    }
    
    console.log('Citation mapping (reference-first approach):', mapping);
    return mapping;
  };

  // Apply citation mapping to content
  const applyCitationMapping = (text, citationMap) => {
    if (!text || Object.keys(citationMap).length === 0) return text;
    
    let formattedText = text;
    
    // Sort entries by key length (descending) to handle longer patterns first
    const sortedEntries = Object.entries(citationMap).sort((a, b) => 
      b[0].length - a[0].length
    );
    
    for (const [originalCitation, numberCitation] of sortedEntries) {
      // Escape special regex characters in the original citation
      const escapedCitation = originalCitation.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const regex = new RegExp(escapedCitation, 'g');
      formattedText = formattedText.replace(regex, numberCitation);
    }
    
    return formattedText;
  };

  // Format references with numerical indices based on refIds order
  const formatNumberedReferences = (refsText, refIds) => {
    if (!refsText || !refIds || refIds.length === 0) {
      return '';
    }
    
    // Create ID to number mapping
    const idToNumber = {};
    refIds.forEach((id, index) => {
      idToNumber[id] = index + 1;
    });
    
    // Parse references from refsText
    const cleanRefsText = refsText.replace(/^References:/i, '').trim();
    const refLines = cleanRefsText.split('\n').filter(line => line.trim());
    
    // Format each reference with numerical index
    const formattedRefs = [];
    
    for (const line of refLines) {
      // Extract the citation ID from reference line
      const idMatch = line.match(/^\[([^\]]+)\](.*)/);
      
      if (idMatch) {
        const id = idMatch[1];
        const content = idMatch[2].trim();
        
        // Look up numerical index for this ID
        const num = idToNumber[id];
        
        if (num !== undefined) {
          formattedRefs.push(`[${num}] ${content}`);
        } else {
          // If no mapping found, keep original
          formattedRefs.push(line);
        }
      } else {
        // Keep lines that don't match the expected format
        formattedRefs.push(line);
      }
    }
    
    return `References:\n${formattedRefs.join('\n')}`;
  };

  // Helper function to extract reference IDs from references text
  const extractReferenceIds = (refsText) => {
    if (!refsText) return [];
    
    const refIds = [];
    const lines = refsText.replace(/^References:/i, '').trim().split('\n');
    
    for (const line of lines) {
      if (!line.trim()) continue;
      
      const match = line.match(/^\[([^\]]+)\]/);
      if (match) {
        refIds.push(match[1].trim());
      }
    }
    
    return refIds;
  };

  // handle evaluation criteria change
  const handleEvaluationCriteriaChange = (newCriteria) => {
    setEvaluationCriteria(newCriteria);
    console.log("Updated evaluation criteria:", newCriteria);
  };

  // Prepare the research data to pass to CriteriaSidebar
  const researchData = {
    researchIdea: confirmedResearchIdea || combinedTopic || "",
    literatureSynthesis: formattedContents.literature || "",
    researchGoals: formattedContents.goals || "",
    studyPlan: formattedContents.plan || ""
  };

  // useEffect hook to update formatted content when citation map or content changes
  useEffect(() => {
    // Create a stable function to regenerate citation mapping
    const regenerateCitationMapping = () => {
      // Extract reference IDs from current allReferences
      const refIds = extractReferenceIds(allReferences);
      
      // Recreate the citation map with merged references
      const combinedContent = `${literatureSynthesis}\n${researchGoals}\n${studyPlan}`;
      const newCitationMap = createCitationMap(combinedContent, refIds);
      
      return {
        newCitationMap,
        formattedContents: {
          literature: applyCitationMapping(literatureSynthesis, newCitationMap),
          goals: applyCitationMapping(researchGoals, newCitationMap),
          plan: applyCitationMapping(studyPlan, newCitationMap),
          references: formatNumberedReferences(allReferences, refIds)
        }
      };
    };
  
    // Always update formatted contents when any of the source contents change
    const { newCitationMap, formattedContents } = regenerateCitationMapping();
    
    setCitationMap(newCitationMap);
    setFormattedContents(formattedContents);
    
    // Update reference tracker
    prevAllReferences.current = allReferences;
    
  }, [literatureSynthesis, researchGoals, studyPlan, allReferences]);

  // Handler for generating research ideas
  const handleGenerateIdeas = async () => {
    if (!researchScope.trim()) {
      setError('Please enter a research idea');
      return;
    }

    trackSeedIdeas();

    setIsLoading(true);
    setError(null);
    setResearchIdeas([]);
    setSelectedResearchIdea('');
    setShowIdeasPanel(true);

    try {
      const response = await fetch(`${API_URL}/api/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({ query: researchScope }),
      });

      const data = await response.json();

      if (response.ok) {
        setResearchIdeas(data.ideas);
        setCombinedTopic(data.combined_topic);
      } else {
        setError(data.message || 'Failed to generate');
      }
    } catch (err) {
      setError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsLoading(false);
    }
  };

  // Handler for research idea selection
  const handleResearchIdeaSelect = (idea) => {
    setSelectedResearchIdea(idea);
  };

  // Handler for confirming research idea selection
  const handleConfirmIdeaSelection = (idea) => {
    setConfirmedResearchIdea(idea);
    setResearchScope(idea);
    setShowIdeasPanel(false);
  };

  // Handler for running all sections
  const handleRunResearchPipeline = async () => {
    if (!researchScope.trim()) {
      setError('Please enter a research idea');
      return;
    }

    trackPipelineRun();

    // Save current version before major pipeline run (only if we have existing content)
    // if (literatureSynthesis || researchGoals || studyPlan || lastProcessedIdeaRef.current) {
    //   saveVersionBeforeChange();
    // }
    saveAllSectionsBeforeChange();

    const query = researchScope.trim();
    
    setIsPipelineRunning(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/api/research_pipeline`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({ query }),
      });

      const data = await response.json();

      if (response.ok) {
        console.log("API response:", data);

        // Show auto-search results if available
        if (data.auto_search_info) {
          const autoSearchInfo = data.auto_search_info;
          
          if (autoSearchInfo.new_papers > 0) {
            const paperTitles = autoSearchInfo.new_papers
              .map(p => `${p.title} (${p.years})`)
              .join('; ');
            setProcessingStatus(`✅ Auto-added ${autoSearchInfo.new_papers} recent papers: ${paperTitles}`);
          } else {
            setProcessingStatus(`ℹ️ Auto-search completed: ${autoSearchInfo.message}`);
          }
          
          // Show the message for a few seconds - longer if papers were added
          setTimeout(() => {
            setProcessingStatus(null);
          }, autoSearchInfo.new_papers > 0 ? 8000 : 4000);
        }     
        
        // Step 1: Extract references and reference IDs
        const { refsText, refIds } = extractAllReferencesFromResponse(data);
        console.log("Extracted references:", refsText);
        console.log("Reference IDs:", refIds);
        
        // Step 2: Remove references sections from content
        const litContent = data.literature.replace(/References:[\s\S]*$/i, '').trim();
        const goalContent = data.research_goals.replace(/References:[\s\S]*$/i, '').trim();
        const planContent = data.study_plan.replace(/References:[\s\S]*$/i, '').trim();
        
        // Step 3: Create combined content for citation mapping
        const combinedContent = `${litContent}\n${goalContent}\n${planContent}`;
        
        // Step 4: Create citation mapping (only for citations with corresponding references)
        const newCitationMap = createCitationMap(combinedContent, refIds);
        
        // Step 5: Apply citation mapping to each content section
        const formattedLit = applyCitationMapping(litContent, newCitationMap);
        const formattedGoals = applyCitationMapping(goalContent, newCitationMap);
        const formattedPlan = applyCitationMapping(planContent, newCitationMap);
        
        // Step 6: Format references with numerical indices
        const formattedRefs = formatNumberedReferences(refsText, refIds);
        
        // Step 7: Update state with processed content
        setLiteratureSynthesis(litContent);
        setResearchGoals(goalContent);
        setStudyPlan(planContent);

        const mergedRefs = mergeReferences(allReferences, refsText);
        const mergedRefIds = extractReferenceIds(mergedRefs);

        setAllReferences(mergedRefs);
        setReferences(mergedRefs);
        setCitationMap(newCitationMap);

        // Create and update numberToCitationMap
        const newNumberToCitationMap = {};
        mergedRefIds.forEach((id, index) => {
          newNumberToCitationMap[index + 1] = id;
        });
        setNumberToCitationMap(newNumberToCitationMap);
        handleUpdateUrlMapping(data.url_mapping);
        
        // Step 8: Set formatted content
        setFormattedContents({
          literature: formattedLit,
          goals: formattedGoals,
          plan: formattedPlan,
          references: formattedRefs
        });

        // Update the confirmed research idea
        setProcessedResearchIdea(query);
        setConfirmedResearchIdea(query);

        lastProcessedIdeaRef.current = query;
        
        // Hide ideas panel if showing
        if (showIdeasPanel) {
          setShowIdeasPanel(false);
        }
      } else {
        setError(data.message || 'Failed to generate research pipeline');
      }
    } catch (err) {
      setError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsPipelineRunning(false);
    }
  };

  // Handler for running all sections
  const handleUpdateFullResearch = async (selectedPapers) => {
    trackPapersSelected();
    trackTotalPapersSelected(selectedPapers.length);
    trackPipelineRun();
    saveAllSectionsBeforeChange();    
    setIsPipelineRunning(true);
    setError(null);
    
    try {
      // Step 1: First download and process the selected papers
      setProcessingStatus('Step 1/2: Downloading and processing selected papers...');
      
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
      
      console.log("Papers downloaded successfully:", downloadData);
      setProcessingStatus(`Step 2/2: Generating full research proposal with selected papers...`);

      // Step 2: Now generate the full research pipeline with the processed papers
      const response = await fetch(`${API_URL}/api/research_pipeline_with_selected_search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({ 
          query: confirmedResearchIdea || researchScope,
          specific_file_ids: selectedPapers.map(paper => paper.Title || paper.DOI || paper.URL).filter(id => id) 
        }),
      });

      const data = await response.json();

      if (response.ok) {
        console.log("API response:", data);
        
        // Step 1: Extract references and reference IDs
        const { refsText, refIds } = extractAllReferencesFromResponse(data);
        console.log("Extracted references:", refsText);
        console.log("Reference IDs:", refIds);
        
        // Step 2: Remove references sections from content
        const litContent = data.literature.replace(/References:[\s\S]*$/i, '').trim();
        const goalContent = data.research_goals.replace(/References:[\s\S]*$/i, '').trim();
        const planContent = data.study_plan.replace(/References:[\s\S]*$/i, '').trim();
        
        // Step 3: Create combined content for citation mapping
        const combinedContent = `${litContent}\n${goalContent}\n${planContent}`;
        
        // Step 4: Create citation mapping (only for citations with corresponding references)
        const newCitationMap = createCitationMap(combinedContent, refIds);
        
        // Step 5: Apply citation mapping to each content section
        const formattedLit = applyCitationMapping(litContent, newCitationMap);
        const formattedGoals = applyCitationMapping(goalContent, newCitationMap);
        const formattedPlan = applyCitationMapping(planContent, newCitationMap);
        
        // Step 6: Format references with numerical indices
        const formattedRefs = formatNumberedReferences(refsText, refIds);
        
        // Step 7: Update state with processed content
        setLiteratureSynthesis(litContent);
        setResearchGoals(goalContent);
        setStudyPlan(planContent);

        const mergedRefs = mergeReferences(allReferences, refsText);
        const mergedRefIds = extractReferenceIds(mergedRefs);

        setAllReferences(mergedRefs);
        setReferences(mergedRefs);
        setCitationMap(newCitationMap);
          
        // Step 8:  Create and update numberToCitationMap
        const newNumberToCitationMap = {};
        mergedRefIds.forEach((id, index) => {
          newNumberToCitationMap[index + 1] = id;
        });
        setNumberToCitationMap(newNumberToCitationMap);
        handleUpdateUrlMapping(data.url_mapping);
        
        // Step 9: Set formatted content
        setFormattedContents({
          literature: formattedLit,
          goals: formattedGoals,
          plan: formattedPlan,
          references: formattedRefs
        });

        setProcessingStatus(`Research proposal successfully generated using ${selectedPapers.length} selected papers!`);
        setTimeout(() => {
          setProcessingStatus(null);
        }, 5000);
        
      } else {
        throw new Error(data.message || 'Failed to update research pipeline');
      }
    } catch (err) {
      setError('Error connecting to the server: ' + err.message);
      console.error('Error:', err);
    } finally {
      setIsPipelineRunning(false);
    }
  };

  // Add this handler function to the App component
  const handleRefineResearch = async (evaluationCriteria, generateNewIdea = true) => {
    if (!confirmedResearchIdea && !researchScope) {
      setError('No research topic available for refinement');
      return;
    }

    // prevConfirmedIdeaRef.current = confirmedResearchIdea;

    // saveVersionBeforeChange();
    saveAllSectionsBeforeChange();
    setIsPipelineRunning(true);
    setError(null);

    try {
      console.log("Refining research with selected improvements:", evaluationCriteria);
      // Prepare the current research data
      const currentResearch = {
        research_idea: confirmedResearchIdea || researchScope,
        literature: literatureSynthesis,
        research_goals: researchGoals,
        study_plan: studyPlan
      };

      // Call the refinement API endpoint
      const response = await fetch(`${API_URL}/api/research_refine`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        mode: 'cors',
        body: JSON.stringify({
          query: confirmedResearchIdea || researchScope,
          current_research: currentResearch,
          evaluation_criteria: evaluationCriteria,
          specific_file_ids: [],
          generate_new_idea: generateNewIdea
        }),
      });

      const data = await response.json();

      if (response.ok) {
        console.log("API refinement response:", data)

        // Show auto-search results if available
        if (data.auto_search_info) {
          const autoSearchInfo = data.auto_search_info;
          
          if (autoSearchInfo.found_papers > 0) {
            const paperTitles = autoSearchInfo.new_papers
              .map(p => `${p.title} (${p.years})`)
              .join('; ');
            setProcessingStatus(`✅ Auto-added recent papers: ${paperTitles}`);
          } else {
            setProcessingStatus(`ℹ️ Auto-search completed: ${autoSearchInfo.message}`);
          }
          
          // Show the message for a few seconds - longer if papers were added
          setTimeout(() => {
            setProcessingStatus(null);
          }, autoSearchInfo.found_papers > 0 ? 8000 : 4000);
        }   
        
        // Update research scope with the new research idea
        if (data.new_research_idea) {
          console.log('Refinement produced new idea:', data.new_research_idea);
          setProcessedResearchIdea(data.new_research_idea);
          setConfirmedResearchIdea(data.new_research_idea);
          setResearchScope(data.new_research_idea);
          
          // Update ref to track this as the last processed idea
          lastProcessedIdeaRef.current = data.new_research_idea;
        } else {
          // If no new idea, the current confirmed idea was processed
          console.log('Refinement kept existing idea:', confirmedResearchIdea);
          setProcessedResearchIdea(confirmedResearchIdea);
          lastProcessedIdeaRef.current = confirmedResearchIdea;
        }
        
        // Extract references and reference IDs
        const { refsText, refIds } = extractAllReferencesFromResponse(data);
        console.log("Extracted references:", refsText);
        console.log("Reference IDs:", refIds);
        
        // Remove references sections from content
        const litContent = data.literature.replace(/References:[\s\S]*$/i, '').trim();
        const goalContent = data.research_goals.replace(/References:[\s\S]*$/i, '').trim();
        const planContent = data.study_plan.replace(/References:[\s\S]*$/i, '').trim();
        
        // Create combined content for citation mapping
        const combinedContent = `${litContent}\n${goalContent}\n${planContent}`;
        
        // Create citation mapping
        const newCitationMap = createCitationMap(combinedContent, refIds);
        
        // Apply citation mapping to each content section
        const formattedLit = applyCitationMapping(litContent, newCitationMap);
        const formattedGoals = applyCitationMapping(goalContent, newCitationMap);
        const formattedPlan = applyCitationMapping(planContent, newCitationMap);
        
        // Format references with numerical indices
        const formattedRefs = formatNumberedReferences(refsText, refIds);
        
        // Update state with processed content
        setLiteratureSynthesis(litContent);
        setResearchGoals(goalContent);
        setStudyPlan(planContent);

        const mergedRefs = mergeReferences(allReferences, refsText);
        const mergedRefIds = extractReferenceIds(mergedRefs);

        setAllReferences(mergedRefs);
        setReferences(mergedRefs);
        setCitationMap(newCitationMap);

        // Create and update numberToCitationMap
        const newNumberToCitationMap = {};
        mergedRefIds.forEach((id, index) => {
          newNumberToCitationMap[index + 1] = id;
        });
        setNumberToCitationMap(newNumberToCitationMap);
        handleUpdateUrlMapping(data.url_mapping);
        
        // Set formatted content
        setFormattedContents({
          literature: formattedLit,
          goals: formattedGoals,
          plan: formattedPlan,
          references: formattedRefs
        });
        
      } else {
        setError(data.message || 'Failed to refine research');
      }
    } catch (err) {
      setError('Error connecting to the server. Please try again.');
      console.error('Error:', err);
    } finally {
      setIsPipelineRunning(false);
    }
  };

  // Handler for saving literature synthesis
  const handleSummarize = (synthesis, refs, urlMapping) => {
    console.log('Summarizing literature with content:', synthesis?.length);
    
    // If synthesis still contains a References section, extract it
    const hasReferencesSection = /References:[\s\S]*$/i.test(synthesis);
    
    let cleanedSynthesis, extractedRefs;
    
    if (hasReferencesSection) {
      // This is coming from a direct API call where we need to extract references
      cleanedSynthesis = removeReferencesSection(synthesis);
      extractedRefs = extractReferences(synthesis);
    } else {
      // This is coming from the LiteratureExploration where refs are already separated
      cleanedSynthesis = synthesis;
      extractedRefs = refs;
    }
    
    // Update the synthesis
    setLiteratureSynthesis(cleanedSynthesis);
    
    // Update the references - Using our merge function instead of replacement
    if (extractedRefs) {
      const mergedRefs = mergeReferences(allReferences, extractedRefs);
      setAllReferences(mergedRefs);
      setReferences(mergedRefs);

      // NEW CODE: Extract reference IDs from the merged references
      const refIds = extractReferenceIds(mergedRefs);
      
      // Create and update numberToCitationMap
      const newNumberToCitationMap = {};
      refIds.forEach((id, index) => {
        newNumberToCitationMap[index + 1] = id;
      });
      setNumberToCitationMap(newNumberToCitationMap);
      console.log('Updated numberToCitationMap:', newNumberToCitationMap);
    }

    if (urlMapping && Object.keys(urlMapping).length > 0) {
      handleUpdateUrlMapping(urlMapping);
    }
    
  };

  // Handler for saving edited research goals
  const handleSaveResearchGoals = (editedContent) => {
    console.log("Updating research goals in parent:", editedContent);
    setResearchGoals(removeReferencesSection(editedContent));
  };

  // Handler for saving edited study plan
  const handleSaveStudyPlan = (editedContent) => {
    console.log("Updating study plan in parent:", editedContent);
    setStudyPlan(removeReferencesSection(editedContent));
  };

  return (
    <CssVarsProvider theme={theme} defaultMode="light">
        <Stack direction="row" spacing = {4} sx={{ 
            display: 'flex', 
            justifyContent: 'space-between', 
            alignItems: 'center',
            flexWrap: 'wrap',
            rowGap: 1,
            maxWidth: '1200px',
            mx: 'auto',
            boxSizing: 'border-box',
            px: 2,
            pt: 2,
          }}>
          <Box>
            <Typography level="h2" sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <img src={Logo} alt="" style={{ width: 40, height: 40 }} />
              ResearchGuru
            </Typography>
            <Typography level="body-md" sx={{ mb: 0, color: 'text.secondary' }}>
              An AI-powered research proposal writer
            </Typography>
          </Box>
          {/* Add Variant Selector at the right */}
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
            <VariantSelector 
              currentVariant={currentVariant}
              onChange={handleVariantChange}
            />
            <ColorModeToggle />
          </Stack>
        </Stack>
      <Box sx={{ 
        display: 'flex', 
        flexDirection: { xs: 'column', md: 'row' },
        alignItems: { xs: 'stretch', md: 'flex-start' },
        columnGap: 3,
        maxWidth: '1200px',
        minHeight: '100vh',
        width: '100%',
        boxSizing: 'border-box',
        px: 2,
        pb: 8, // keep the floating log panel clear of the content
        mx: 'auto',
      }}>
        {/* Main Content */}
        <Sheet 
          sx={{ 
            flex: { md: '1 1 0' },
            minWidth: 0,
            p: 3,
            my: 2,
            bgcolor: 'background.surface',
            borderRadius: 'md',
            boxShadow: 'xs',
            overflowY: 'auto',
          }}>
          {/* Research Scope Section */}
          <Box sx={{ mb: 3 }}>
            <Textarea
              placeholder="Enter your research idea here. If you are uncertain, type any research topics (e.g., automated fact-checking, human-centered AI) and click 'Generate Seed Ideas' button to help you create some."
              minRows={2}
              value={researchScope}
              onChange={(e) => setResearchScope(e.target.value)}
              sx={{ ...embeddedSurface, '--Textarea-focusedThickness': '1px', mb: 2, width: '100%', px: 2, py: 1.25 }}
            />
            <Stack direction="row" spacing={2} sx={{
              justifyContent: 'flex-start',
              alignItems:'center',
              }}>
              <Button 
                size="sm" 
                variant="outlined" 
                color="primary"
                onClick={handleGenerateIdeas}
                disabled={isLoading || isPipelineRunning || !featureFlags.allowGenerateIdeas}
                startDecorator={isLoading ? <CircularProgress size="sm" /> : <IdeaIcon />}
              >
                {isLoading ? 'Generating...' : 'Generate seed ideas'}
              </Button>
              <Button 
                size="sm" 
                color="primary"
                onClick={handleRunResearchPipeline}
                disabled={isPipelineRunning || isLoading}
                startDecorator={isPipelineRunning ? <CircularProgress size="sm" /> : null}
              >
                {isPipelineRunning ? 'Processing...' : 'Generate full proposal'}
              </Button>
            </Stack>
          </Box>

          {/* Error message */}
          {error && (
            <Box sx={{ 
              mb: 2, 
              p: 1, 
              bgcolor: 'danger.softBg', 
              color: 'danger.softColor',
              borderRadius: 'sm',
              fontSize: 'sm' 
            }}>
              {error}
            </Box>
          )}
          {processingStatus && (
            <Alert color="success" sx={{ mb: 2 }}>
              {processingStatus}
            </Alert>
          )}

          {/* Research Ideas Results */}
          {researchIdeas.length > 0 && showIdeasPanel && (
            <ResearchIdeasSelector 
              ideas={researchIdeas} 
              combinedTopic={combinedTopic} 
              onSelectIdea={handleResearchIdeaSelect}
              onConfirmSelection={handleConfirmIdeaSelection}
            />
          )}

          <Divider sx={{ my: 3, opacity: 0.6 }} />

          {/* Step 1: Literature Exploration */}
          <LiteratureExploration 
            selectedArticles={selectedArticles}
            onToggleArticle={toggleArticle}
            onSummarize={handleSummarize}
            selectedResearchIdea={confirmedResearchIdea || combinedTopic} 
            synthesis={literatureSynthesis}
            formattedSynthesis={formattedContents.literature}
            references={allReferences}
            formattedReferences={formattedContents.references}
            citationMap={citationMap}
            isProcessing={isPipelineRunning}
            allowContentEditing={featureFlags.allowContentEditing}
            allowLLMInstructions={featureFlags.allowLLMInstructions}
            allowLiteratureSearch={featureFlags.allowLiteratureSearch}
            allowTextRevise={featureFlags.allowTextRevise} 
            showCompareButton={true}
            onCompare={handleOpenComparison}
            // onCreateSnapshot={handleCreateSnapshot}
            onCreateSnapshot={() => handleCreateSnapshotForSection('literature')}
            onUpdateFullResearch={handleUpdateFullResearch}
          />

          <Divider sx={{ my: 3, opacity: 0.6 }} />

          {/* Step 2: Research Goals */}
          <ResearchGoals 
            selectedQuestions={selectedQuestions}
            onToggleQuestion={toggleQuestion}
            synthesis={researchGoals}
            literatureSynthesis={literatureSynthesis}
            formattedSynthesis={formattedContents.goals}
            references={allReferences}
            formattedReferences={formattedContents.references}
            citationMap={citationMap}
            isProcessing={isPipelineRunning}
            onSaveContent={handleSaveResearchGoals}
            confirmedResearchIdea={confirmedResearchIdea || researchScope}
            onUpdateReferences={(newRefs) => {
              // Merge with existing references
              const mergedRefs = mergeReferences(allReferences, newRefs);
              setAllReferences(mergedRefs);
              setReferences(mergedRefs);
            }}
            onUpdateUrlMapping={handleUpdateUrlMapping}
            allowContentEditing={featureFlags.allowContentEditing}
            allowLLMInstructions={featureFlags.allowLLMInstructions}
            allowTextRevise={featureFlags.allowTextRevise} 
            showCompareButton={true}
            onCompare={handleOpenComparison}
            // onCreateSnapshot={handleCreateSnapshot}
            onCreateSnapshot={() => handleCreateSnapshotForSection('goals')}
          />

          <Divider sx={{ my: 3, opacity: 0.6 }} />

          {/* Step 3: Study Plan */}
          <StudyPlan 
            synthesis={studyPlan}
            formattedSynthesis={formattedContents.plan}
            references={allReferences}
            formattedReferences={formattedContents.references}
            citationMap={citationMap}
            isProcessing={isPipelineRunning}
            onSaveContent={handleSaveStudyPlan}
            literatureSynthesis={literatureSynthesis}
            researchGoals={researchGoals}
            confirmedResearchIdea={confirmedResearchIdea || researchScope}
            onUpdateReferences={(newRefs) => {
              // Merge with existing references
              const mergedRefs = mergeReferences(allReferences, newRefs);
              setAllReferences(mergedRefs);
              setReferences(mergedRefs);
            }}
            onUpdateUrlMapping={handleUpdateUrlMapping}
            allowContentEditing={featureFlags.allowContentEditing}
            allowLLMInstructions={featureFlags.allowLLMInstructions}
            allowTextRevise={featureFlags.allowTextRevise} 
            showCompareButton={true}
            onCompare={handleOpenComparison}
            // onCreateSnapshot={handleCreateSnapshot}
            onCreateSnapshot={() => handleCreateSnapshotForSection('plan')}
          />
        </Sheet>

        {/* Right Sidebar with stacked components */}
        <Box sx={{ 
                width: { xs: '100%', md: '340px', lg: '380px' },
                flexShrink: 0,
                display: 'flex',
                flexDirection: 'column',
                gap: 3,
                my: 2,
              }}>
                {/* Criteria Sidebar - First in stack */}
                <Sheet 
                  sx={{ 
                    p: 3,
                    borderRadius: 'md',
                    boxShadow: 'xs',
                    bgcolor: 'background.surface',
                  }}>
                  <CriteriaSidebar 
                    onEvaluationChange={handleEvaluationCriteriaChange}
                    onRefineResearch={handleRefineResearch}
                    researchData={researchData}
                    allowCustomImprovements={featureFlags.allowCustomImprovements}
                    allowSuggestedImprovements={featureFlags.allowSuggestedImprovements} 
                    allowEvaluationStep={featureFlags.allowEvaluationStep}
                    autoSelectAllImprovements={featureFlags.autoSelectAllImprovements}
                  />
                </Sheet>

                {/* Research Pipeline Summary - Second in stack */}
                <Sheet 
                  sx={{ 
                    p: 3,
                    borderRadius: 'md',
                    boxShadow: 'xs',
                    bgcolor: 'background.surface',
                    height: 'fit-content',
                  }}>
                  <SelectionSidebar 
                    selectedResearchIdea={confirmedResearchIdea}
                    combinedTopic={combinedTopic}
                    selectedArticles={selectedArticles}
                    literatureSynthesis={formattedContents.literature}
                    researchGoals={formattedContents.goals}
                    studyPlan={formattedContents.plan}
                    references={formattedContents.references}
                    selectedQuestions={selectedQuestions}
                    currentVariant={currentVariant}
                    citationUrlMap={citationUrlMap}
                    numberToCitationMap={numberToCitationMap}
                  />
                </Sheet>
              </Box>
      </Box>

      <LogDisplay />

      <ComparisonModal
        open={comparisonModalOpen}
        onClose={handleCloseComparison}
        currentVersion={{
          researchIdea: processedResearchIdea || confirmedResearchIdea || '',
          literatureSynthesis: formattedContents.literature || '', // Use formatted content
          researchGoals: formattedContents.goals || '',           // Use formatted content
          studyPlan: formattedContents.plan || '',                // Use formatted content
          references: formattedContents.references || ''          // Use formatted references
        }}
        // previousVersion={previousVersion}
        previousVersion={{
          raw: {
            researchIdea: previousIdea?.raw?.researchIdea || '',
            literatureSynthesis: previousLiterature?.raw?.literatureSynthesis || '',
            researchGoals: previousGoals?.raw?.researchGoals || '',
            studyPlan: previousPlan?.raw?.studyPlan || '',
            references: previousLiterature?.raw?.references || previousGoals?.raw?.references || previousPlan?.raw?.references || '',
          },
          formatted: {
            researchIdea: previousIdea?.formatted?.researchIdea || '',
            literatureSynthesis: previousLiterature?.formatted?.literatureSynthesis || '',
            researchGoals: previousGoals?.formatted?.researchGoals || '',
            studyPlan: previousPlan?.formatted?.studyPlan || '',
            references: previousLiterature?.formatted?.references || previousGoals?.formatted?.references || previousPlan?.formatted?.references || '',
          },
          // Use the timestamp of the section that triggered the comparison
          timestamp: triggeredSection === 'literature' ? previousLiterature?.timestamp :
                    triggeredSection === 'goals' ? previousGoals?.timestamp :
                    triggeredSection === 'plan' ? previousPlan?.timestamp :
                    triggeredSection === 'idea' ? previousIdea?.timestamp : new Date()
        }}
        triggeredSection={triggeredSection}
        onRevert={handleVersionRevert}
      />

    </CssVarsProvider>
  );
}

export default App;