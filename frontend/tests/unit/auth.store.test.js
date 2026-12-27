import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { REFRESH_KEY, useAuthStore } from '@/stores/auth.js';
import { jsonResponse, problemResponse, REFRESH_TOKEN, tokenPair } from './helpers/fetch.js';

describe('хранилище входа', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('вход хранит пару и читает пользователя из маркера', async () => {
    const fetchMock = vi.fn(() => jsonResponse(200, tokenPair()));
    vi.stubGlobal('fetch', fetchMock);
    const auth = useAuthStore();

    await auth.login('alice@example.com', 'dance-evening-2026');

    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/auth/token');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      email: 'alice@example.com',
      password: 'dance-evening-2026',
    });
    expect(auth.user).toEqual({ id: 'aaaaaaaa-0000-4000-8000-000000000001', role: 'visitor' });
    expect(localStorage.getItem(REFRESH_KEY)).toBe(REFRESH_TOKEN);
    expect(auth.isLoggedIn).toBe(true);
  });

  it('параллельные запросы делят одно обновление маркера', async () => {
    localStorage.setItem(REFRESH_KEY, REFRESH_TOKEN);
    const fetchMock = vi.fn(() => jsonResponse(200, tokenPair()));
    vi.stubGlobal('fetch', fetchMock);
    const auth = useAuthStore();

    const tokens = await Promise.all([auth.accessToken(), auth.accessToken(), auth.accessToken()]);

    expect(new Set(tokens).size).toBe(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/auth/refresh');
  });

  it('обрыв связи при обновлении не выходит из системы', async () => {
    localStorage.setItem(REFRESH_KEY, REFRESH_TOKEN);
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))),
    );
    const auth = useAuthStore();

    await expect(auth.accessToken()).rejects.toMatchObject({ status: 0, type: 'network' });

    expect(auth.isLoggedIn).toBe(true);
    expect(localStorage.getItem(REFRESH_KEY)).toBe(REFRESH_TOKEN);
  });

  it('отвергнутый обновляющий маркер удаляет маркеры', async () => {
    localStorage.setItem(REFRESH_KEY, REFRESH_TOKEN);
    vi.stubGlobal(
      'fetch',
      vi.fn(() => problemResponse(401, 'unauthorized')),
    );
    const auth = useAuthStore();

    await expect(auth.refresh()).rejects.toMatchObject({ status: 401 });

    expect(auth.isLoggedIn).toBe(false);
    expect(auth.user).toBeNull();
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull();
  });

  it('выход удаляет маркеры локально', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => jsonResponse(200, tokenPair())),
    );
    const auth = useAuthStore();
    await auth.login('alice@example.com', 'dance-evening-2026');

    auth.logout();

    expect(auth.isLoggedIn).toBe(false);
    expect(auth.user).toBeNull();
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull();
  });
});
