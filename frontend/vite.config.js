import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  base: '/',
  server: {
    proxy: {
      '/review_text': 'http://localhost:8000',
      '/review_image': 'http://localhost:8000',
      '/review_detailed': 'http://localhost:8000',
    }
  }
})
