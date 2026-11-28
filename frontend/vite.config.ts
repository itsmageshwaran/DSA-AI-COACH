import http from 'node:http'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const backendHttp = process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'
const backendWs = backendHttp.replace(/^http/, 'ws')
const keepAliveAgent = new http.Agent({ keepAlive: true })

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: backendHttp,
        changeOrigin: true,
        agent: keepAliveAgent,
      },
      '/ws': {
        target: backendWs,
        ws: true,
        changeOrigin: true,
      },
      '/catalog': {
        target: backendHttp,
        changeOrigin: true,
        agent: keepAliveAgent,
      },
      '/health': {
        target: backendHttp,
        changeOrigin: true,
        agent: keepAliveAgent,
      },
    },
  },
})
