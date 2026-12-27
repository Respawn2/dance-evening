import vue from '@vitejs/plugin-vue';
import { defineConfig } from 'vitest/config';

// Компонентные и контрактные тесты: jsdom вместо браузера, настоящая сеть —
// только в контрактных (им нужен работающий сервис). Сквозные — Playwright.
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': new URL('./src', import.meta.url).pathname },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['tests/unit/setup.js'],
    include: ['tests/unit/**/*.test.js', 'tests/contract/**/*.test.js'],
    testTimeout: 15_000,
  },
});
