// Операции API над единым модулем обращения: афиша, вечер, состав.

import { request } from './client.js';

/**
 * Вечер в афише.
 * @typedef {object} EveningSummary
 * @property {string} id
 * @property {string} category вид вечера; расширяемое перечисление
 * @property {string} title
 * @property {string} venue_name
 * @property {string} starts_at
 * @property {string} ends_at
 * @property {string} status состояние вечера; расширяемое перечисление
 * @property {number} price_leader_rub
 * @property {number} price_follower_rub
 */

/**
 * Страница вечера.
 * @typedef {EveningSummary & {organizer_id: string, capacity: number,
 *   allowed_dance_roles: string[]}} EveningFull
 */

/**
 * Состав «Кто идёт».
 * @typedef {object} Attendance
 * @property {{leaders: number, followers: number, total: number}} counts
 * @property {Array<{nickname: string, dance_role: string|null}>} [participants]
 */

/**
 * @typedef {{items: EveningSummary[]}} EveningsPage
 * @typedef {{items: import('./registrations.js').Registration[]}} RegistrationsPage
 */

/** Афиша: анонсированные вечера, по дате; категория — необязательный фильтр. */
export function fetchEvenings(category) {
  const query = category ? `?category=${encodeURIComponent(category)}` : '';
  return request(`/v1/evenings${query}`, {
    auth: false,
    schema: 'EveningsPage',
  });
}

/** Страница вечера с ценами, вместимостью и допустимыми ролями записи. */
export function fetchEvening(eveningId) {
  return request(`/v1/evenings/${eveningId}`, {
    auth: false,
    schema: 'EveningFull',
  });
}

/** Состав записей: счётчики и ники с ролями. */
export function fetchAttendance(eveningId) {
  return request(`/v1/evenings/${eveningId}/attendance`, {
    auth: false,
    schema: 'AttendanceResponse',
  });
}
