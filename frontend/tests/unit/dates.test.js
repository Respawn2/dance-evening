import { describe, expect, it } from 'vitest';

import {
  formatDate,
  formatInterval,
  formatPrice,
  formatStart,
  formatTime,
  hasStarted,
} from '@/utils/dates.js';

const STARTS = '2030-11-15T20:00:00+00:00';
const ENDS = '2030-11-15T23:00:00+00:00';

describe('даты и суммы', () => {
  it('дата и время начала — по UTC', () => {
    expect(formatDate(STARTS)).toBe('пт, 15 ноября');
    expect(formatTime(STARTS)).toBe('20:00');
    expect(formatStart(STARTS)).toBe('пт, 15 ноября, 20:00');
  });

  it('тот же момент в другом поясе даёт ту же строку', () => {
    expect(formatDate('2030-11-15T23:00:00+03:00')).toBe('пт, 15 ноября');
    expect(formatTime('2030-11-15T23:00:00+03:00')).toBe('20:00');
  });

  it('интервал вечера — одной строкой', () => {
    expect(formatInterval(STARTS, ENDS)).toBe('пт, 15 ноября, 20:00–23:00');
  });

  it('цена в рублях без копеек', () => {
    expect(formatPrice(700)).toBe(`700\u00a0₽`);
    expect(formatPrice(0)).toBe(`0\u00a0₽`);
  });

  it('вечер начался в момент начала: интервал полуоткрытый', () => {
    expect(hasStarted(STARTS, new Date('2030-11-15T20:00:00Z'))).toBe(true);
    expect(hasStarted(STARTS, new Date('2030-11-15T19:59:59Z'))).toBe(false);
  });
});
