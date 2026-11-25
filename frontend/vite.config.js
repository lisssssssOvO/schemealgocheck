import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Прокси на бэкенд для обхода CORS
      '/api': {
        target: 'http://localhost:8001',
        changeOrigin: true,
        // Обрезаем /api, так как бэкенд ждёт пути вида /auth/login
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
