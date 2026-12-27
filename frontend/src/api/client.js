// Единая точка обращения к API: предел времени, маркер, повтор после
// обновления, понятный отказ от посредника и проверка по схеме.
//
// Компоненты не вызывают fetch сами: иначе каждая экранная форма напишет
// обработку ошибок по-своему, а предел времени и маркер забудутся.

import { useAuthStore } from '@/stores/auth.js';

import { ApiError } from './errors.js';
import { validateResponse } from './validate.js';

// Относительный адрес: в разработке его перенаправляет Vite, в сборке — nginx
export const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api';
export const TIMEOUT_MS = 10_000;
const PROBLEM_MEDIA_TYPE = 'application/problem+json';

/**
 * Выполняет запрос к API и проверяет ответ.
 *
 * @param {string} path путь начиная с /v1/…
 * @param {object} [options]
 * @param {string} [options.method] метод HTTP, по умолчанию GET
 * @param {object} [options.body] тело запроса (JSON)
 * @param {string} [options.schema] имя схемы, по которой проверяется ответ
 * @param {boolean} [options.auth] нужен ли маркер доступа (по умолчанию да)
 * @param {boolean} [options.retried] повтор уже был — второе обновление запрещено
 * @param {string} [options.idempotencyKey] заголовок Idempotency-Key
 * @returns {Promise<unknown>} разобранное тело ответа (null для 204)
 * @throws {ApiError} отказ сети, предел времени, код ошибки
 * @throws {ContractError} ответ не соответствует схеме
 */
export async function request(path, options = {}) {
  const { method = 'GET', body, schema, auth = true, retried = false, idempotencyKey } = options;
  const authStore = useAuthStore();

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey;
  const token = auth ? await authStore.accessToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (caught) {
    // Имя, а не instanceof: DOMException прерывания не наследует Error этой страницы
    if (caught !== null && typeof caught === 'object' && caught.name === 'AbortError') {
      throw new ApiError(0, { type: 'timeout', title: 'Сервер не ответил' });
    }
    throw new ApiError(0, { type: 'network', title: 'Нет связи с сервером' });
  } finally {
    clearTimeout(timer);
  }

  // Маркер истёк: одно обновление и повтор с новым маркером; флаг retried
  // запрещает второе обновление — иначе недействительный обновляющий маркер
  // даёт бесконечный рекурсивный цикл
  if (response.status === 401 && auth && !retried) {
    await authStore.refresh();
    return request(path, {
      method,
      body,
      schema,
      auth,
      retried: true,
      idempotencyKey,
    });
  }

  if (!response.ok) {
    await throwApiError(response);
  }
  if (response.status === 204) {
    return null;
  }
  const payload = await response.json();
  return schema ? validateResponse(schema, payload) : payload;
}

async function throwApiError(response) {
  const isProblem = response.headers.get('content-type')?.includes(PROBLEM_MEDIA_TYPE);
  if (!isProblem && response.status >= 500) {
    // Остановленный сервис за посредником отдаёт 502/504 страницей HTML, а не
    // проблемой: показываем «Сервер недоступен» и предлагаем повтор
    throw new ApiError(response.status, {
      type: 'unavailable',
      title: 'Сервер недоступен',
    });
  }
  // Проблема RFC 9457 разбирается как есть; тело не-JSON (например, текст от
  // посредника с 4xx) — пустая проблема: остаётся код и общий текст
  throw new ApiError(response.status, await response.json().catch(() => ({})));
}
