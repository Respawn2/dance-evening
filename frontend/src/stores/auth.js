// Маркеры доступа: доступ — в памяти, обновляющий — в localStorage.
//
// Цена выбора записана в ADR-0008: обновляющий маркер доступен любому скрипту
// страницы, поэтому скрипты не вставляются из данных (запрет v-html).
// Выход удаляет маркеры локально: сервер их не отзывает (ADR-0004).

import { defineStore } from 'pinia';
import { computed, ref } from 'vue';

import { request } from '@/api/client.js';
import { ApiError } from '@/api/errors.js';

export const REFRESH_KEY = 'evenings.refresh';
export const UNAUTHORIZED = 'https://api.evenings.example/problems/unauthorized';

/** Идентификатор пользователя и роль — из полезной нагрузки маркера (без проверки подписи). */
function decodeClaims(token) {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    return { id: payload.sub ?? null, role: payload.role ?? null };
  } catch {
    return { id: null, role: null };
  }
}

function readRefreshToken() {
  return localStorage.getItem(REFRESH_KEY);
}

export const useAuthStore = defineStore('auth', () => {
  /** Маркер доступа — только в памяти страницы. */
  const access = ref(null);
  /**
   * Обновляющий маркер. localStorage не реактивен: значение дублируется
   * в ref, иначе «Выйти» после выхода продолжал бы показывать вход.
   */
  const refreshToken = ref(readRefreshToken());
  /** @type {import('vue').Ref<{id: string|null, role: string|null}|null>} */
  const user = ref(null);
  let refreshPromise = null;

  // Обновляющий маркер ещё не проверен, но позволяет показать «Выйти» сразу
  // после перезагрузки; если он устарел, первый же запрос приведёт к выходу
  const isLoggedIn = computed(() => access.value !== null || refreshToken.value !== null);

  function storePair(pair) {
    access.value = pair.access_token;
    refreshToken.value = pair.refresh_token;
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
    user.value = decodeClaims(pair.access_token);
  }

  /** Вход по почте и паролю. */
  async function login(email, password) {
    const pair = await request('/v1/auth/token', {
      method: 'POST',
      body: { email, password },
      auth: false,
      schema: 'TokenPair',
    });
    storePair(pair);
  }

  /**
   * Обновляет маркер доступа; параллельные вызовы делят одно обращение.
   * Три запроса с 401 запускают один обмен с сервером, а не три: лишние
   * обращения и гонку записи в localStorage никто не хочет.
   */
  function refresh() {
    if (!refreshPromise) {
      refreshPromise = doRefresh().finally(() => {
        refreshPromise = null;
      });
    }
    return refreshPromise;
  }

  async function doRefresh() {
    if (refreshToken.value === null) {
      logout();
      throw new ApiError(401, {
        type: UNAUTHORIZED,
        title: 'Требуется маркер доступа',
      });
    }
    try {
      const pair = await request('/v1/auth/refresh', {
        method: 'POST',
        body: { refresh_token: refreshToken.value },
        auth: false,
        schema: 'TokenPair',
      });
      storePair(pair);
      return pair.access_token;
    } catch (error) {
      // Выход — только когда сервер отверг обновляющий маркер (401, 400):
      // обрыв связи не выбрасывает из системы, маркер остаётся до следующей попытки
      if (error instanceof ApiError && (error.status === 401 || error.status === 400)) {
        logout();
      }
      throw error;
    }
  }

  /** Удаляет маркеры локально; серверный маркер действует до истечения срока. */
  function logout() {
    access.value = null;
    refreshToken.value = null;
    user.value = null;
    localStorage.removeItem(REFRESH_KEY);
  }

  /** Маркер для заголовка; при отсутствии обновляет по обновляющему маркеру. */
  async function accessToken() {
    if (access.value !== null) {
      return access.value;
    }
    if (refreshToken.value === null) {
      return null;
    }
    const token = await refresh();
    return token ?? null;
  }

  return { access, user, isLoggedIn, login, refresh, logout, accessToken };
});
