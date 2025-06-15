import React, { useState } from 'react';
import {
  Button,
  Modal,
  ModalDialog,
  ModalClose,
  Typography,
  Textarea,
  Stack,
  Box
} from '@mui/joy';
import EditNoteIcon from '@mui/icons-material/EditNote';
import { trackLLMInstruction } from './analytics';

const InstructionPopup = ({
  onSubmit,
  disabled = false,
  buttonText = "Instruct LLM to revise",
  placeholderText = "Enter instructions..."
}) => {
  // State for modal open/close
  const [open, setOpen] = useState(false);
  
  // State for instruction text
  const [instruction, setInstruction] = useState('');

  // Handle opening the modal
  const handleOpen = () => setOpen(true);
  
  // Handle closing the modal
  const handleClose = () => {
    setOpen(false);
    // Clear instruction when closing without submitting
    setInstruction('');
  };

  // Handle instruction submission
  const handleSubmit = () => {
    if (instruction.trim()) {
      trackLLMInstruction();
      onSubmit(instruction);
      setInstruction('');
      setOpen(false);
    }
  };

  return (
    <>
      {/* Button to open the modal */}
      <Button
        size="sm"
        variant="outlined"
        color="warning"
        startDecorator={<EditNoteIcon />}
        onClick={handleOpen}
        disabled={disabled}
      >
        {buttonText}
      </Button>

      {/* Modal Dialog */}
      <Modal
        open={open}
        onClose={handleClose}
      >
        <ModalDialog
          aria-labelledby="instruction-modal-title"
          aria-describedby="instruction-modal-description"
          size="md"
        >
          <ModalClose />
          <Typography id="instruction-modal-title" level="h3" component="h3">
            Instruct LLM to revise
          </Typography>
          <Typography id="instruction-modal-description" sx={{ maxWidth: 400 }}>
            Please describe how this section should be revised. 
            The system may retrieve additional academic sources based on your feedback.
          </Typography>
          
          <Stack spacing={4}>
            <Textarea
              placeholder={placeholderText}
              minRows={5}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              sx={{ width: '100%' }}
              autoFocus
            />
            
            <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
              <Button variant="plain" color="neutral" onClick={handleClose}>
                Cancel
              </Button>
              <Button variant="solid" color="primary" onClick={handleSubmit}>
                Submit
              </Button>
            </Box>
          </Stack>
        </ModalDialog>
      </Modal>
    </>
  );
};

export default InstructionPopup;