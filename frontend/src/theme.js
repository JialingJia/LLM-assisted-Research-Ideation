import { extendTheme } from '@mui/joy/styles';

const fontFamily = 'system-ui, Avenir, Helvetica, Arial, sans-serif';

// Small tweaks on top of Joy UI's defaults: softer page backgrounds, stronger
// secondary text, and slightly larger small print.
const theme = extendTheme({
  colorSchemes: {
    light: {
      palette: {
        background: { body: '#f4f5f7', surface: '#ffffff' },
        text: {
          secondary: 'var(--joy-palette-neutral-700)',
          tertiary: 'var(--joy-palette-neutral-600)',
        },
      },
    },
    dark: {
      palette: {
        background: {
          body: '#0f1317',
          surface: '#181d23',
          popup: '#1f252c',
          level1: '#20262d',
          level2: '#2a3139',
        },
        text: {
          primary: '#e6eaef',
          secondary: '#b8c1cc',
          tertiary: '#9aa5b1',
        },
      },
    },
  },
  fontFamily: { body: fontFamily, display: fontFamily },
  typography: {
    'body-md': { lineHeight: 1.6 },
    'body-sm': { fontSize: '0.9rem', lineHeight: 1.6 },
    'body-xs': { fontSize: '0.8125rem', fontWeight: 400, lineHeight: 1.55 },
  },
});

// Shared look for places you type or start from: a soft fill with no box, and an
// outline only while hovering or typing.
export const embeddedSurface = {
  bgcolor: 'color-mix(in srgb, var(--joy-palette-background-level1) 45%, transparent)',
  border: '1px solid transparent',
  borderRadius: 'md',
  boxShadow: 'none',
  transition: 'background-color 0.2s ease, border-color 0.2s ease',
  '&:hover': { borderColor: 'divider' },
  '&:focus-within': {
    bgcolor: 'background.surface',
    borderColor: 'primary.outlinedBorder',
  },
};

export default theme;
