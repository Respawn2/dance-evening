// Проверка ответов сервера по схемам из openapi.yaml во время выполнения.
//
// Чистый JavaScript не проверяет типы при сборке — проверка переносится на
// границу с API (ADR-0008): ответ, не прошедший схему, превращается в явную
// ошибку контракта, а не в пустую отрисовку.

import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';

import { ContractError } from './errors.js';
import { schemas } from './schemas.js';

const ajv = new Ajv2020({ allErrors: true, strict: false });
addFormats(ajv);

// Скомпилированные схемы кешируются: компиляция дорогая, ответов много
const validators = new Map();

/**
 * Проверяет тело ответа по именованной схеме описания API.
 *
 * @param {string} schemaName — имя схемы, например `EveningsPage`
 * @param {unknown} payload — разобранный JSON ответа
 * @returns {T} то же тело, если оно соответствует схеме
 * @throws {ContractError} тело не соответствует схеме
 */
export function validateResponse(schemaName, payload) {
  if (!validators.has(schemaName)) {
    const schema = schemas[schemaName];
    if (!schema) {
      throw new Error(`Схема ${schemaName} отсутствует в src/api/schemas.js`);
    }
    validators.set(schemaName, ajv.compile({ ...schema, definitions: schemas.definitions }));
  }
  const validate = validators.get(schemaName);
  if (!validate(payload)) {
    throw new ContractError(schemaName, validate.errors);
  }
  return payload;
}
