import { defineConfig, devices } from '@playwright/test';

// Локально сценарий идёт против Vite (5173, перенаправление /api); в конвейере
//(BASE_URL=http://localhost:3001) — против собранного клиента за nginx,
// который поднимает docker compose. Один прогон: вход по меткам, повторная
// отправка формы, доступность.
const BASE_URL = process.env.BASE_URL ?? 'http://localhost:5173';

export default defineConfig({
  testDir: './tests/e2e',
  globalSetup: './tests/e2e/global-setup.js',
  fullyParallel: false,
  // Один работник: сценарии меняют одни и те же записи, предел входа —
  // 5 попыток в минуту с адреса (чтобы не получить 429 в соседнем тесте)
  workers: 1,
  retries: 0,
  timeout: 30_000,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: BASE_URL,
    trace: 'retain-on-failure',
    // Состояние входа готовит global-setup (обновляющий маркер в localStorage)
    storageState: 'playwright/.auth/alice.json',
  },
  projects: [
    {
      name: 'e2e',
      testMatch: /.*\.spec\.js$/,
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1280, height: 800 },
      },
    },
    {
      name: 'a11y',
      testMatch: /.*\.a11y\.js$/,
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1280, height: 800 },
      },
    },
  ],
  // Сервер разработки поднимается, если BASE_URL ещё не отвечает (локально);
  // когда отвечает собранный клиент из docker compose — используется он
  webServer: process.env.BASE_URL
    ? undefined
    : {
        command: 'npm run dev -- --port 5173 --strictPort',
        url: BASE_URL,
        reuseExistingServer: true,
        timeout: 60_000,
      },
});
