// Подготовка сквозных сценариев: чистые демо-данные и сохранённое состояние
// входа. Вход — один, по API: предел сервера — 5 попыток в минуту, и второй
// вход через форму остаётся сценарию «вход, запись и отмена».
import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const API = process.env.API_BASE_URL ?? 'http://localhost:8080';
const BASE_URL = process.env.BASE_URL ?? 'http://localhost:5173';
const PASSWORD = process.env.TEST_PASSWORD ?? 'dance-evening-2026';
const EMAIL = 'alice@example.com';
/** Ключ, под которым клиент хранит обновляющий маркер (src/stores/auth.js). */
const REFRESH_KEY = 'evenings.refresh';
/** Путь, который назван в playwright.config.js (storageState). */
const STATE_PATH = fileURLToPath(new URL('../../playwright/.auth/alice.json', import.meta.url));

export default async function globalSetup() {
  const tokenResponse = await fetch(`${API}/v1/auth/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMAIL, password: PASSWORD }),
  });
  if (!tokenResponse.ok) {
    throw new Error(`Вход по API не удался: ${tokenResponse.status} ${await tokenResponse.text()}`);
  }
  const pair = await tokenResponse.json();
  const headers = {
    Authorization: `Bearer ${pair.access_token}`,
    'Content-Type': 'application/json',
  };

  // Действующие записи Алисы сняты: сценарии начинают с пустыми «Моими записями»
  const mine = await fetch(`${API}/v1/registrations`, { headers }).then((response) =>
    response.json(),
  );
  for (const item of mine.items) {
    if (item.status === 'active' || item.status === 'confirmed') {
      await fetch(`${API}/v1/registrations/${item.id}/cancellation`, {
        method: 'POST',
        headers,
        body: '{}',
      });
    }
  }

  // Состояние входа без формы: клиент обновит маркер доступа при загрузке
  await mkdir(fileURLToPath(new URL('../../playwright/.auth/', import.meta.url)), {
    recursive: true,
  });
  await writeFile(
    STATE_PATH,
    JSON.stringify({
      cookies: [],
      origins: [
        {
          origin: new URL(BASE_URL).origin,
          localStorage: [{ name: REFRESH_KEY, value: pair.refresh_token }],
        },
      ],
    }),
  );
}
