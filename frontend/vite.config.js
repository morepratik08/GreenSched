import react from '@vitejs/plugin-react'
import { cwd } from 'node:process'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, cwd(), 'GREENSCHED_')
  const proxy = {
    '/api': {
      target: env.GREENSCHED_API_PROXY || 'http://127.0.0.1:8000',
      changeOrigin: true,
      rewrite: (path) => path.replace(/^\/api/, ''),
    },
  }
  return { plugins: [react()], server: { proxy }, preview: { proxy } }
})
