const ANALYTICS_STORAGE_KEY = 'research_app_analytics';
const PROCESSED_PAPERS_KEY = 'processed_papers_ids';

// Initialize analytics data structure with variant tracking
const initAnalytics = (currentVariant = 'FULL') => {
  const defaultAnalytics = {
    downloadsCount: 0,
    seedIdeasCount: 0, 
    searchQueriesCount: 0,
    processAndSynthesisCount: 0,
    editorSaveCount: 0,
    researchRegenerationCount: 0,
    pipelineRunCount: 0,
    llmInstructionCount: 0,
    evaluationFeedbackCount: 0,
    generateMoreReflectionsCount: 0,
    customImprovementsCount: 0,
    selectedPapersCount: 0,       
    selectedImprovementsCount: 0,  
    totalPapersSelected: 0,   
    totalImprovementsSelected: 0, 
    textReviseCount:0,
    startDate: new Date().toISOString(),
    currentVariant: currentVariant
  };
  
  localStorage.setItem(ANALYTICS_STORAGE_KEY, JSON.stringify(defaultAnalytics));
  
  // Initialize the processed papers tracking
  if (!localStorage.getItem(PROCESSED_PAPERS_KEY)) {
    localStorage.setItem(PROCESSED_PAPERS_KEY, JSON.stringify([]));
  }
  
  return defaultAnalytics;
};

// Get current analytics data
const getAnalytics = () => {
  const data = localStorage.getItem(ANALYTICS_STORAGE_KEY);
  return data ? JSON.parse(data) : initAnalytics();
};

// Update specific metric
const incrementMetric = (metricName) => {
  const analytics = getAnalytics();
  analytics[metricName]++;
  localStorage.setItem(ANALYTICS_STORAGE_KEY, JSON.stringify(analytics));
  return analytics;
};

// Update the current variant
export const updateVariant = (variant) => {
  const analytics = getAnalytics();
  analytics.currentVariant = variant;
  localStorage.setItem(ANALYTICS_STORAGE_KEY, JSON.stringify(analytics));
  return analytics;
};

// Get processed papers IDs
export const getProcessedPaperIds = () => {
  const data = localStorage.getItem(PROCESSED_PAPERS_KEY);
  return data ? JSON.parse(data) : [];
};

// Set processed papers IDs
export const setProcessedPaperIds = (paperIds) => {
  localStorage.setItem(PROCESSED_PAPERS_KEY, JSON.stringify(paperIds));
};

// Track newly selected papers (avoiding duplicates)
export const trackNewPapers = (papers) => {
  // Get previously processed papers
  const processedIds = getProcessedPaperIds();
  
  // Filter to only count papers that haven't been processed yet
  const newPapers = papers.filter(paper => {
    // Use paper.Title as the unique identifier
    const paperId = paper.Title;
    return !processedIds.includes(paperId);
  });
  
  // Track the action if there are any papers
  if (papers.length > 0) {
    incrementMetric('selectedPapersCount');
  }
  
  // Only add new papers to the total count
  if (newPapers.length > 0) {
    const analytics = getAnalytics();
    analytics.totalPapersSelected += newPapers.length;
    localStorage.setItem(ANALYTICS_STORAGE_KEY, JSON.stringify(analytics));
    
    // Update the processed papers list to include all current selections
    const newProcessedIds = [
      ...processedIds,
      ...newPapers.map(paper => paper.Title)
    ];
    setProcessedPaperIds(newProcessedIds);
  }
};

// Tracking functions
export const trackDownload = () => incrementMetric('downloadsCount');
export const trackSeedIdeas = () => incrementMetric('seedIdeasCount');
export const trackSearchQuery = () => incrementMetric('searchQueriesCount');
export const trackProcessSynthesis = () => incrementMetric('processAndSynthesisCount');
export const trackEditorSave = () => incrementMetric('editorSaveCount');
export const trackResearchRegeneration = () => incrementMetric('researchRegenerationCount');
export const trackPipelineRun = () => incrementMetric('pipelineRunCount');
export const trackLLMInstruction = () => incrementMetric('llmInstructionCount'); 
export const trackEvaluationFeedback = () => incrementMetric('evaluationFeedbackCount');
export const trackGenerateMoreReflections = () => incrementMetric('generateMoreReflectionsCount');
export const trackCustomImprovement = () => incrementMetric('customImprovementsCount');
export const trackPapersSelected = () => incrementMetric('selectedPapersCount');
export const trackImprovementsSelected = () => incrementMetric('selectedImprovementsCount');
export const trackTextRevision = () => incrementMetric('textReviseCount');

// Legacy functions maintained for backward compatibility
export const trackTotalPapersSelected = (count) => {
  const analytics = getAnalytics();
  analytics.totalPapersSelected += count;
  localStorage.setItem(ANALYTICS_STORAGE_KEY, JSON.stringify(analytics));
  return analytics;
};

export const trackTotalImprovementsSelected = (count) => {
  const analytics = getAnalytics();
  analytics.totalImprovementsSelected += count;
  localStorage.setItem(ANALYTICS_STORAGE_KEY, JSON.stringify(analytics));
  return analytics;
};

// Get analytics summary and reset
export const getAnalyticsSummaryAndReset = (currentVariant) => {
  const analytics = getAnalytics();
  const startDate = new Date(analytics.startDate);
  const now = new Date();
  const cycleTimeHours = ((now - startDate) / (1000 * 60 * 60)).toFixed(2);
  
  // Get variant name in a readable format
  const variantName = analytics.currentVariant || 'FULL';

  // Calculate average papers selected per action
  const avgPapersSelected = analytics.selectedPapersCount > 0 
    ? (analytics.totalPapersSelected / analytics.selectedPapersCount).toFixed(2) 
    : 0;
    
  // Calculate average improvements selected per action
  const avgImprovementsSelected = analytics.selectedImprovementsCount > 0 
    ? (analytics.totalImprovementsSelected / analytics.selectedImprovementsCount).toFixed(2) 
    : 0;
  
  // Create summary
  const summary = `
## User Interaction Statistics

* **Interface version:** ${variantName}
* **Session duration:** ${cycleTimeHours} hours
* **Seed ideas generated:** ${analytics.seedIdeasCount}
* **Literature searches performed:** ${analytics.searchQueriesCount}
* **Process and synthesis operations:** ${analytics.processAndSynthesisCount}
* **LLM instruction submissions:** ${analytics.llmInstructionCount}
* **LLM text revise submissions:** ${analytics.textReviseCount}
* **Editor content saves:** ${analytics.editorSaveCount}
* **Research regenerations:** ${analytics.researchRegenerationCount}
* **Research pipeline runs:** ${analytics.pipelineRunCount}
* **Evaluation feedback actions:** ${analytics.evaluationFeedbackCount}
* **More reflections requested:** ${analytics.generateMoreReflectionsCount}
* **Custom improvements added:** ${analytics.customImprovementsCount}
* **Papers selection events:** ${analytics.selectedPapersCount} (avg ${avgPapersSelected} papers/event)
* **Improvements selection events:** ${analytics.selectedImprovementsCount} (avg ${avgImprovementsSelected} improvements/event)
`;

  // Reset for next cycle, maintaining the current variant
  initAnalytics(currentVariant || analytics.currentVariant);
  
  // Reset processed papers
  setProcessedPaperIds([]);
  
  return summary;
};

// Initialize on first import
initAnalytics();