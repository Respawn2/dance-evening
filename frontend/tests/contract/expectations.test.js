// Контрактные тесты: настоящий клиент (его модули API и схемы) против
// работающего сервиса с демо-данными. Проверяют то, что клиент ждёт от
// сервера (docs/api/consumer-expectations.md): ответы проходят по схемам,
// вечера и записи названы, повтор записи идемпотентен, отказ — проблема.
//
// Сервис поднимается до запуска: API_BASE_URL (по умолчанию http://localhost:8080)
// читает vitest.contract.config.js, TEST_PASSWORD — пароль демо-пользователей.
// Входов в лимитер — два на прогон: предел сервера — 5 попыток в минуту.
import { createPinia, setActivePinia } from 'pinia';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { request } from '@/api/client.js';
import { ApiError } from '@/api/errors.js';
import { fetchAttendance, fetchEvening, fetchEvenings } from '@/api/evenings.js';
import {
  cancelRegistration,
  createRegistration,
  fetchMyRegistrations,
} from '@/api/registrations.js';
import { useAuthStore } from '@/stores/auth.js';

const API = import.meta.env.VITE_API_BASE_URL;
const PASSWORD = process.env.TEST_PASSWORD ?? 'dance-evening-2026';
const EMAIL = 'bob@example.com';
const BOB_ID = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2';
const DANCE_ID = 'eeeeeeee-0000-4000-8000-000000000001';
const QUIZ_ID = 'eeeeeeee-0000-4000-8000-000000000002';
const UNKNOWN_ID = '00000000-0000-4000-8000-000000000000';
const PROBLEMS = 'https://api.evenings.example/problems/';

setActivePinia(createPinia());

describe('контракт с работающим сервисом', () => {
  const auth = useAuthStore();
  let createdId = null;

  beforeAll(async () => {
    await auth.login(EMAIL, PASSWORD);
  });

  afterAll(async () => {
    // Демо-данные остаются чистыми для следующего прогона
    if (createdId === null) return;
    const mine = await fetchMyRegistrations().catch(() => ({ items: [] }));
    if (mine.items.some((item) => item.id === createdId && item.status !== 'cancelled')) {
      await cancelRegistration(createdId).catch(() => undefined);
    }
  });

  it('вход выдаёт маркер с идентификатором пользователя, обновление — новую пару', async () => {
    expect(auth.user).toEqual({ id: BOB_ID, role: 'visitor' });

    const token = await auth.refresh();

    expect(token).toMatch(/^ey/);
    expect(auth.isLoggedIn).toBe(true);
  });

  it('неверный пароль — 401 с проблемой RFC 9457', async () => {
    const response = await fetch(`${API}/v1/auth/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: EMAIL, password: 'not-the-password-2026' }),
    });

    expect(response.status).toBe(401);
    expect(response.headers.get('content-type')).toContain('application/problem+json');
    const problem = await response.json();
    expect(problem.type).toBe(`${PROBLEMS}unauthorized`);
    expect(problem.request_id).toBeTruthy();
  });

  it('афиша проходит по схеме и содержит демо-вечера', async () => {
    const page = await fetchEvenings();

    const titles = page.items.map((item) => item.title);
    expect(titles).toContain('Бачата в баре «Ленинград»');
    expect(titles).toContain('Квиз-вечер: музыка 90-х');
    expect(page.items.every((item) => item.status === 'announced')).toBe(true);
  });

  it('фильтр по категории возвращает только её', async () => {
    const page = await fetchEvenings('quiz');

    expect(page.items.length).toBeGreaterThan(0);
    expect(page.items.every((item) => item.category === 'quiz')).toBe(true);
  });

  it('страница вечера называет допустимые роли записи', async () => {
    const dance = await fetchEvening(DANCE_ID);
    const quiz = await fetchEvening(QUIZ_ID);

    expect(dance.allowed_dance_roles).toEqual(['leader', 'follower']);
    expect(quiz.allowed_dance_roles).toEqual([]);
    expect(dance.capacity).toBeGreaterThan(0);
  });

  it('состав «Кто идёт» согласован: счётчик равен числу участников', async () => {
    const attendance = await fetchAttendance(DANCE_ID);

    expect(attendance.counts.total).toBe(attendance.participants?.length ?? 0);
    expect(attendance.counts.leaders + attendance.counts.followers).toBeLessThanOrEqual(
      attendance.counts.total,
    );
  });

  it('запись называет вечер; повтор с тем же ключом возвращает ту же запись', async () => {
    const key = crypto.randomUUID();
    const created = await createRegistration(QUIZ_ID, null, key);
    createdId = created.id;

    expect(created.status).toBe('active');
    expect(created.dance_role).toBeNull();
    expect(created.evening_title).toBe('Квиз-вечер: музыка 90-х');
    expect(new Date(created.evening_starts_at).toISOString()).toBe('2030-11-18T19:00:00.000Z');

    const replay = await createRegistration(QUIZ_ID, null, key);

    expect(replay.id).toBe(created.id);
  });

  it('«Мои записи» проходят по схеме и содержат созданную запись с названием вечера', async () => {
    const mine = await fetchMyRegistrations();

    const item = mine.items.find((entry) => entry.id === createdId);
    expect(item).toBeDefined();
    expect(item.evening_title).toBe('Квиз-вечер: музыка 90-х');
    expect(mine.items.every((entry) => entry.user_id === BOB_ID)).toBe(true);
  });

  it('отмена возвращает запись со статусом cancelled', async () => {
    const cancelled = await cancelRegistration(createdId);

    expect(cancelled.id).toBe(createdId);
    expect(cancelled.status).toBe('cancelled');
  });

  it('неизвестный вечер — проблема 404 с кодом обращения', async () => {
    const error = await fetchEvening(UNKNOWN_ID).catch((caught) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(404);
    expect(error.type).toBe(`${PROBLEMS}evening-not-found`);
    expect(error.requestId).toBeTruthy();
    expect(error.userMessage).toMatch('Вечер не найден');
  });

  it('маркер обязателен: «Мои записи» без входа — 401', async () => {
    const error = await request('/v1/registrations', { auth: false }).catch((caught) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(401);
    expect(error.type).toBe(`${PROBLEMS}unauthorized`);
  });
});
