import vue from '@vitejs/plugin-vue';
import { defineConfig } from 'vite';

// Псевдоним @ → src: импорты не зависят от вложенности файла
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': new URL('./src', import.meta.url).pathname },
  },
  server: {
    // Разработка: браузер обращается к тому же источнику (5173), Vite
    // перенаправляет /api на сервис — CORS не участвует, как и в сборке за nginx
    proxy: {
      '/api': {
        target: process.env.API_PROXY_TARGET ?? 'http://localhost:8080',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
});
