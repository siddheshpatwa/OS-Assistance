import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    // Proxy API calls to FastAPI backend — avoids CORS in dev
    proxy: {
      '/chat': 'http://localhost:8000',
      '/upload': 'http://localhost:8000',
      '/documents': 'http://localhost:8000',
      '/search': 'http://localhost:8000',
      '/memory': 'http://localhost:8000',
      '/workflows': 'http://localhost:8000',
      '/sessions': 'http://localhost:8000',
      '/tools': 'http://localhost:8000',
      '/voice': 'http://localhost:8000',
      '/debug': 'http://localhost:8000',
    },
  },
})
