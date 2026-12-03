import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'

const proxy = { '/api': process.env.API_PROXY || 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ['recharts'],
          workflow: ['@xyflow/react'],
          motion: ['framer-motion'],
          forms: ['zod', 'react-hook-form'],
        },
      },
    },
  },
  server: { host: '0.0.0.0', proxy },
  preview: { proxy },
})
