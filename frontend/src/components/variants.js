export const VARIANTS = {
    FULL: "full",
    MEDIUM_CONTROL: "medium",
    MINIMUM_CONTROL: "minimum"
  };

export const getFeatureFlagsForVariant = (variant) => {
    switch (variant) {
      case VARIANTS.MEDIUM_CONTROL:
        return {
          allowContentEditing: false,         
          allowLLMInstructions: true,    
          allowLiteratureSearch: true,        
          allowGenerateIdeas: true,        
          allowCustomImprovements: false,      
          allowSuggestedImprovements: true,  
          allowRunPipeline: true,   
          allowEvaluationStep: false,
          autoSelectAllImprovements: false,
          allowTextRevise: false,
        };
      
      case VARIANTS.MINIMUM_CONTROL:
        return {
          allowContentEditing: false, 
          allowLLMInstructions: false,   
          allowLiteratureSearch: false,   
          allowGenerateIdeas: true,    
          allowCustomImprovements: false,   
          allowSuggestedImprovements: true,
          allowRunPipeline: true,        
          allowEvaluationStep: false,
          autoSelectAllImprovements: true,
          allowTextRevise: false,
        };
      
      case VARIANTS.FULL:
      default:
        return {
          allowContentEditing: true,
          allowLLMInstructions: true,
          allowLiteratureSearch: true,
          allowGenerateIdeas: true,
          allowCustomImprovements: true,
          allowSuggestedImprovements: true,
          allowRunPipeline: true,
          allowEvaluationStep: true,
          autoSelectAllImprovements: false,
          allowTextRevise: true,
        };
    }
  };