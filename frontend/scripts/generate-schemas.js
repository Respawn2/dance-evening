// Порождает src/api/schemas.js из описания API (docs/api/openapi.yaml).
//
// Схемы не копируются руками: копия расходится с описанием, а конвейер
// проверяет, что порождённый файл совпадает с описанием
// (`npm run schemas && git diff --exit-code src/api/schemas.js`).
//
// Что меняется при порождении:
//   * `#/components/schemas/` -> `#/definitions/` — ajv ищет ссылки в definitions;
//   * у расширяемых перечислений снимается `enum`: сервер вправе добавить
//     новый вид вечера или состояние записи, и список не должен превращаться
//     в ошибку контракта из-за одного нового значения. Клиент рисует
//     неизвестное значение запасной подписью.
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import yaml from 'js-yaml';

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const specPath = here('../../docs/api/openapi.yaml');
const targetPath = here('../src/api/schemas.js');

// Перечисления, которые сервер расширяет без новой версии API.
// Роль в паре (dance_role) сюда не входит: ведущий и ведомый — закрытый словарь.
const EXTENSIBLE_ENUMS = {
  EveningSummary: ['category', 'status'],
  RegistrationResponse: ['status'],
};

const spec = yaml.load(readFileSync(specPath, 'utf8'));
const schemas = JSON.parse(
  JSON.stringify(spec.components.schemas).replaceAll('#/components/schemas/', '#/definitions/'),
);

for (const [name, fields] of Object.entries(EXTENSIBLE_ENUMS)) {
  for (const field of fields) {
    delete schemas[name]?.properties?.[field]?.enum;
  }
}

const header = `// ПОРОЖДЁННЫЙ ФАЙЛ. Не править руками: изменение потеряется при
// следующем \`npm run schemas\`. Источник — docs/api/openapi.yaml.
// Порождено scripts/generate-schemas.js.
/* eslint-disable */
// prettier-ignore
`;

const body = `const definitions = ${JSON.stringify(schemas, null, 2)};

// По имени схемы (schemas.EveningsPage) и все определения для ссылок $ref
export const schemas = { definitions, ...definitions };
`;
writeFileSync(targetPath, `${header}${body}`);

const names = Object.keys(schemas).sort();
// eslint-disable-next-line no-console -- вывод команды в терминал
console.log(`Схем порождено: ${names.length} (${names.join(', ')})`);
