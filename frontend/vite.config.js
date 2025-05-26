import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command }) => {
  const config = {
    plugins: [react()],
    // envDir:"../"
  };
  
  if (command === 'serve') {
    // Development mode only
    config.server = {
      proxy: {
        '/api': {
          target: 'https://llm-assisted-ri-backend.up.railway.app',
          changeOrigin: true,
        },
      },
    };
  }
  
  return config;
});