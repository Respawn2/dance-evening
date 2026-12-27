import { fileURLToPath } from 'node:url';
import vue from '@vitejs/plugin-vue';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  test: {
    environment: 'node',
    include: ['tests/contract/**/*.test.js'],
    setupFiles: ['./tests/contract/setup.js'],
    env: {
      VITE_API_BASE_URL: process.env.API_BASE_URL ?? 'http://localhost:8080',
    },
    testTimeout: 15_000,
  },
});
