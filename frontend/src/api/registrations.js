// Операции API над единым модулем обращения: запись, мои записи, отмена.

import { request } from './client.js';

/**
 * Запись на вечер.
 * @typedef {object} Registration
 * @property {string} id
 * @property {string} evening_id
 * @property {string} user_id
 * @property {string|null} dance_role
 * @property {string} status состояние записи; расширяемое перечисление
 * @property {string} [evening_title] добавлено по требованию потребителя
 * @property {string} [evening_starts_at] добавлено по требованию потребителя
 */

/**
 * Записаться на вечер.
 *
 * @param {string} eveningId
 * @param {string|null} danceRole роль в паре; null для нетанцевального вечера
 * @param {string} idempotencyKey один ключ на отправку формы — порождает форма
 * @returns {Promise<Registration>}
 */
export function createRegistration(eveningId, danceRole, idempotencyKey) {
  return request(`/v1/evenings/${eveningId}/registrations`, {
    method: 'POST',
    body: { dance_role: danceRole },
    schema: 'RegistrationResponse',
    idempotencyKey,
  });
}

/** Мои записи: свежие сверху, с названием и началом вечера. */
export function fetchMyRegistrations() {
  return request('/v1/registrations', { schema: 'RegistrationsPage' });
}

/** Отменить свою запись; посетителю причина не нужна. */
export function cancelRegistration(registrationId) {
  return request(`/v1/registrations/${registrationId}/cancellation`, {
    method: 'POST',
    body: {},
    schema: 'RegistrationResponse',
  });
}
