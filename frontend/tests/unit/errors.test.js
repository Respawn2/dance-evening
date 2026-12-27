import { describe, expect, it } from 'vitest';

import { ApiError, ContractError, USER_MESSAGES } from '@/api/errors.js';

const PROBLEMS = 'https://api.evenings.example/problems/';

describe('ошибки API', () => {
  it('текст для пользователя берётся по виду проблемы, а не по detail', () => {
    const error = new ApiError(409, {
      type: `${PROBLEMS}evening-full`,
      title: 'Мест нет',
      detail: 'evening eeee… capacity 40 reached',
    });

    expect(error.userMessage).toBe(USER_MESSAGES[`${PROBLEMS}evening-full`]);
    expect(error.userMessage).not.toMatch('capacity');
  });

  it('незнакомый вид показывает title сервера, без title — общую фразу', () => {
    expect(new ApiError(400, { type: `${PROBLEMS}new-kind`, title: 'Новый вид' }).userMessage).toBe(
      'Новый вид',
    );
    expect(new ApiError(400, {}).userMessage).toBe('Что-то пошло не так');
  });

  it('повтор имеет смысл для сети, 429 и 5xx', () => {
    expect(new ApiError(0, { type: 'network' }).isRetryable).toBe(true);
    expect(new ApiError(429, {}).isRetryable).toBe(true);
    expect(new ApiError(503, {}).isRetryable).toBe(true);
    expect(new ApiError(404, {}).isRetryable).toBe(false);
    expect(new ApiError(409, {}).isRetryable).toBe(false);
  });

  it('все виды проблем сервера из описания API имеют текст', () => {
    const kinds = [
      'unauthorized',
      'rate-limit-exceeded',
      'evening-not-found',
      'registration-not-found',
      'evening-full',
      'already-registered',
      'evening-already-started',
      'registration-not-active',
      'forbidden',
      'validation-failed',
      'invalid-dance-role',
      'idempotency-key-reused',
      'internal-error',
    ];
    for (const kind of kinds) {
      expect(USER_MESSAGES[`${PROBLEMS}${kind}`], kind).toBeTruthy();
    }
  });

  it('ContractError не повторяется и называет схему', () => {
    const error = new ContractError('EveningFull', [{ instancePath: '/title' }]);

    expect(error.schema).toBe('EveningFull');
    expect(error.errors).toEqual([{ instancePath: '/title' }]);
    expect(error.isRetryable).toBe(false);
    expect(error.requestId).toBe('');
    expect(error.userMessage).toMatch('неожиданном виде');
  });
});
