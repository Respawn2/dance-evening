// Хранилище клиента рассчитано на localStorage браузера; в node его
// заменяет Map в памяти — для одного прогона этого достаточно.
const store = new Map();

globalThis.localStorage = {
  getItem: (key) => store.get(key) ?? null,
  setItem: (key, value) => store.set(key, String(value)),
  removeItem: (key) => store.delete(key),
  clear: () => store.clear(),
};
