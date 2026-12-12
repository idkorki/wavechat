import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// При локальной разработке Vite перенаправляет REST-запросы и WebSocket-подключения
// на сервер FastAPI, поэтому клиент обращается к относительным путям /api и /ws.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
})
