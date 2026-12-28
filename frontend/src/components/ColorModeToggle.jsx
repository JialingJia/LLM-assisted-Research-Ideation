import React, { useEffect } from 'react';
import { IconButton, Tooltip } from '@mui/joy';
import { useColorScheme } from '@mui/joy/styles';
import DarkModeIcon from '@mui/icons-material/DarkModeOutlined';
import LightModeIcon from '@mui/icons-material/LightModeOutlined';

const ColorModeToggle = () => {
  const { mode, setMode } = useColorScheme();
  const isDark = mode === 'dark';
  const label = isDark ? 'Switch to light mode' : 'Switch to dark mode';

  // Keeps an open page in step with the time of day (see index.html)
  useEffect(() => {
    const sync = () => setMode(window.themeByTime.current());
    const timer = setInterval(sync, 60 * 1000);
    document.addEventListener('visibilitychange', sync);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', sync);
    };
  }, [setMode]);

  const toggle = () => {
    const next = isDark ? 'light' : 'dark';
    window.themeByTime.choose(next);
    setMode(next);
  };

  return (
    <Tooltip title={label} size="sm">
      <IconButton
        size="sm"
        variant="outlined"
        color="neutral"
        aria-label={label}
        onClick={toggle}
      >
        {isDark ? <LightModeIcon /> : <DarkModeIcon />}
      </IconButton>
    </Tooltip>
  );
};

export default ColorModeToggle;
