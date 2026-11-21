import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Все запросы с /api уходят на бэкенд, поэтому браузер считает их
      // запросами к своему же origin и CORS не срабатывает.
      '/api': {
        target: 'http://localhost:8001',
        changeOrigin: true,
        // Бэкенд отвечает по путям без /api (/auth/login, /schemas),
        // поэтому префикс /api при проксировании срезается.
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
