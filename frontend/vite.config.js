import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const apiPort = process.env.CET6FOLIO_PORT || process.env.CET6COACH_PORT || '8765'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:' + apiPort, changeOrigin: true },
    },
  },
})
