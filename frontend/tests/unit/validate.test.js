import { describe, expect, it } from 'vitest';

import { ContractError } from '@/api/errors.js';
import { validateResponse } from '@/api/validate.js';

const evening = {
  id: 'eeeeeeee-0000-4000-8000-000000000001',
  category: 'dance',
  title: 'Бачата в баре «Ленинград»',
  venue_name: 'Бар «Ленинград»',
  starts_at: '2030-11-15T20:00:00+00:00',
  ends_at: '2030-11-15T23:00:00+00:00',
  status: 'announced',
  price_leader_rub: 700,
  price_follower_rub: 500,
};

describe('validateResponse', () => {
  it('ответ по схеме возвращается как есть', () => {
    const page = { items: [evening] };
    expect(validateResponse('EveningsPage', page)).toBe(page);
  });

  it('новое значение расширяемого перечисления — не ошибка контракта', () => {
    const page = { items: [{ ...evening, category: 'lecture', status: 'postponed' }] };

    expect(validateResponse('EveningsPage', page)).toEqual(page);
  });

  it('отсутствующее поле — ошибка контракта с путём', () => {
    const withoutTitle = { ...evening };
    delete withoutTitle.title;

    expect(() => validateResponse('EveningsPage', { items: [withoutTitle] })).toThrow(
      ContractError,
    );
    try {
      validateResponse('EveningsPage', { items: [withoutTitle] });
    } catch (error) {
      expect(error.schema).toBe('EveningsPage');
      expect(error.errors[0].instancePath).toBe('/items/0');
      expect(error.errors[0].params.missingProperty).toBe('title');
    }
  });

  it('роль в паре — закрытый словарь', () => {
    const registration = {
      id: 'rrrrrrrr-0000-4000-8000-000000000001',
      evening_id: evening.id,
      user_id: 'aaaaaaaa-0000-4000-8000-000000000001',
      dance_role: 'solo',
      status: 'active',
    };

    expect(() => validateResponse('RegistrationResponse', registration)).toThrow(ContractError);
  });

  it('неизвестное имя схемы — ошибка программиста, не контракта', () => {
    expect(() => validateResponse('NoSuchSchema', {})).toThrow('NoSuchSchema');
  });
});
