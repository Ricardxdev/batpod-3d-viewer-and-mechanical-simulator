import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';

const rootDir = import.meta.dirname;

export default defineConfig({
  base: '/batpod-3d-viewer-and-mechanical-simulator/',
  plugins: [react()],
  resolve: {
    alias: {
      '@specs': path.resolve(rootDir, 'specs'),
      '@': path.resolve(rootDir, 'src'),
    },
  },
  server: {
    port: 5173,
    strictPort: false,
  },
  test: {
    environment: 'node',
    include: ['src/tests/**/*.test.ts'],
  },
});
