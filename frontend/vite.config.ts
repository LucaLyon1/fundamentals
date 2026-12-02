/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // L'API FastAPI (uvicorn) tourne sur le port 8000 : pas de CORS ni d'URL à configurer.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  test: {
    environment: 'jsdom',
    env: { TZ: 'Europe/Paris' },
    setupFiles: ['./src/test-setup.ts'],
  },
})
