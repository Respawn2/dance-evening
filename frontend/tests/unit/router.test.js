import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { router } from '@/router/index.js';
import { REFRESH_TOKEN } from './helpers/fetch.js';

describe('маршруты', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
    // Прокрутка после перехода: jsdom её не умеет и печатает ошибку
    vi.stubGlobal('scrollTo', vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('«Мои записи» без входа перенаправляют на вход с возвратом', async () => {
    await router.push('/my');

    expect(router.currentRoute.value.name).toBe('login');
    expect(router.currentRoute.value.query.redirect).toBe('/my');
  });

  it('«Мои записи» открыты тому, у кого есть обновляющий маркер', async () => {
    localStorage.setItem('evenings.refresh', REFRESH_TOKEN);

    await router.push('/my');

    expect(router.currentRoute.value.name).toBe('my-registrations');
  });

  it('афиша и страница вечера открыты без входа', async () => {
    await router.push('/evenings/eeeeeeee-0000-4000-8000-000000000001');

    expect(router.currentRoute.value.name).toBe('evening');
  });

  it('неизвестный адрес — страница «не найдено»', async () => {
    await router.push('/no/such/page');

    expect(router.currentRoute.value.name).toBe('not-found');
  });
});
