import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { request } from '@/api/client.js';
import { ApiError, ContractError } from '@/api/errors.js';
import { REFRESH_KEY, useAuthStore } from '@/stores/auth.js';
import {
  htmlResponse,
  jsonResponse,
  problemResponse,
  REFRESH_TOKEN,
  tokenPair,
} from './helpers/fetch.js';

const NEW_REFRESH_TOKEN = 'refresh-token-fedcba9876543210';

describe('request', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  /** Состояние после перезагрузки страницы: обновляющий маркер есть, доступа нет. */
  function stubFetchAfterReload() {
    localStorage.setItem(REFRESH_KEY, REFRESH_TOKEN);
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockResolvedValueOnce(jsonResponse(200, tokenPair()));
    return fetchMock;
  }

  it('после перезагрузки маркер доступа получается по обновляющему', async () => {
    const fetchMock = stubFetchAfterReload();

    await expect(useAuthStore().accessToken()).resolves.toMatch(/^ey/);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/auth/refresh');
  });

  it('401 обновляет маркер и повторяет запрос с новым маркером', async () => {
    const fetchMock = stubFetchAfterReload();
    await useAuthStore().accessToken();
    fetchMock.mockClear();
    const pair = { ...tokenPair(), refresh_token: NEW_REFRESH_TOKEN };
    fetchMock
      .mockResolvedValueOnce(problemResponse(401, 'unauthorized'))
      .mockResolvedValueOnce(jsonResponse(200, pair))
      .mockResolvedValueOnce(jsonResponse(200, { items: [] }));

    await expect(request('/v1/registrations', { schema: 'RegistrationsPage' })).resolves.toEqual({
      items: [],
    });

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      '/api/v1/registrations',
      '/api/v1/auth/refresh',
      '/api/v1/registrations',
    ]);
    expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe(`Bearer ${pair.access_token}`);
    expect(localStorage.getItem(REFRESH_KEY)).toBe(NEW_REFRESH_TOKEN);
  });

  it('повторный 401 не запускает второе обновление', async () => {
    const fetchMock = stubFetchAfterReload();
    await useAuthStore().accessToken();
    fetchMock.mockClear();
    fetchMock
      .mockResolvedValueOnce(problemResponse(401, 'unauthorized'))
      .mockResolvedValueOnce(jsonResponse(200, tokenPair()))
      .mockResolvedValueOnce(problemResponse(401, 'unauthorized'));

    await expect(request('/v1/registrations')).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
    });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it('5xx без проблемы — «Сервер недоступен» с возможностью повтора', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => htmlResponse(502)),
    );

    const error = await request('/v1/evenings', { auth: false }).catch((caught) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(502);
    expect(error.type).toBe('unavailable');
    expect(error.userMessage).toMatch('Сервер недоступен');
    expect(error.isRetryable).toBe(true);
  });

  it('предел времени — отказ с видом timeout', async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_url, { signal }) =>
          new Promise((_, reject) => {
            // Браузер прерывает fetch исключением с именем AbortError
            signal.addEventListener('abort', () =>
              reject(Object.assign(new Error('The operation was aborted'), { name: 'AbortError' })),
            );
          }),
      ),
    );

    const outcome = request('/v1/evenings', { auth: false }).catch((caught) => caught);
    await vi.advanceTimersByTimeAsync(10_000);

    await expect(outcome).resolves.toMatchObject({ name: 'ApiError', status: 0, type: 'timeout' });
  });

  it('ответ не по схеме — ContractError с именем схемы', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => jsonResponse(200, { items: [{ id: 'not-a-uuid' }] })),
    );

    const error = await request('/v1/evenings', { auth: false, schema: 'EveningsPage' }).catch(
      (caught) => caught,
    );

    expect(error).toBeInstanceOf(ContractError);
    expect(error.schema).toBe('EveningsPage');
    expect(error.errors.length).toBeGreaterThan(0);
    expect(error.isRetryable).toBe(false);
  });

  it('проблема сервера разбирается: вид, код обращения, ошибки полей', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        problemResponse(422, 'validation-failed', {
          detail: 'Проверьте перечисленные поля',
          errors: [{ field: 'dance_role', message: 'Выберите роль' }],
        }),
      ),
    );

    const error = await request('/v1/evenings/x/registrations', { method: 'POST', body: {} }).catch(
      (caught) => caught,
    );

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(422);
    expect(error.type).toBe('https://api.evenings.example/problems/validation-failed');
    expect(error.requestId).toBe('req-42');
    expect(error.fields).toEqual([{ field: 'dance_role', message: 'Выберите роль' }]);
    expect(error.isRetryable).toBe(false);
  });

  it('Idempotency-Key уходит заголовком', async () => {
    const fetchMock = vi.fn(() => jsonResponse(200, { items: [] }));
    vi.stubGlobal('fetch', fetchMock);

    await request('/v1/evenings/x/registrations', {
      method: 'POST',
      body: { dance_role: 'leader' },
      idempotencyKey: '11111111-1111-4111-8111-111111111111',
    });

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('/api/v1/evenings/x/registrations');
    expect(init.headers['Idempotency-Key']).toBe('11111111-1111-4111-8111-111111111111');
    expect(init.body).toBe('{"dance_role":"leader"}');
  });

  it('без обновляющего маркера заголовок Authorization не ставится', async () => {
    const fetchMock = vi.fn(() => jsonResponse(200, { items: [] }));
    vi.stubGlobal('fetch', fetchMock);

    await request('/v1/registrations');

    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });
});
