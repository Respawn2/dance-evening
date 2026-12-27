// Ошибки обращения к API — в сообщения для человека.
//
// Поле `detail` проблемы RFC 9457 написано для разработчика («user u-1
// already registered»), поэтому пользователю показывается текст по полю
// `type` — машиночитаемому виду проблемы. Неизвестный вид не остаётся без
// текста: берётся `title` сервера, а нет и его — общая фраза.

const PROBLEMS = 'https://api.evenings.example/problems/';

/** Сообщения по виду проблемы; для видов, которых нет в таблице, — title. */
export const USER_MESSAGES = {
  // Виды самого клиента (сетевые отказы)
  network: 'Нет связи с сервером. Проверьте подключение и повторите.',
  timeout: 'Сервер не ответил за 10 секунд. Повторите ещё раз.',
  unavailable: 'Сервер недоступен. Мы уже знаем о проблеме — повторите через минуту.',
  // Виды сервера
  [`${PROBLEMS}unauthorized`]: 'Нужен вход. Войдите, пожалуйста, снова.',
  [`${PROBLEMS}rate-limit-exceeded`]: 'Слишком много попыток. Подождите минуту и повторите.',
  [`${PROBLEMS}evening-not-found`]: 'Вечер не найден: возможно, его отменили.',
  [`${PROBLEMS}registration-not-found`]: 'Запись не найдена.',
  [`${PROBLEMS}evening-full`]: 'Мест на этот вечер больше нет.',
  [`${PROBLEMS}already-registered`]: 'Вы уже записаны на этот вечер.',
  [`${PROBLEMS}evening-already-started`]: 'Вечер уже начался — запись закрыта.',
  [`${PROBLEMS}registration-not-active`]: 'Запись уже прекращена.',
  [`${PROBLEMS}forbidden`]: 'Для этого действия нужны права организатора.',
  [`${PROBLEMS}validation-failed`]: 'Проверьте заполнение полей.',
  [`${PROBLEMS}invalid-dance-role`]: 'Для танцевального вечера выберите роль в паре.',
  [`${PROBLEMS}idempotency-key-reused`]:
    'Запрос уже отправлен с другими данными. Обновите страницу.',
  [`${PROBLEMS}internal-error`]: 'Внутренняя ошибка сервера. Повторите позже.',
};

/** Отказ сети или предел времени: кода состояния нет. */
export const NETWORK_STATUS = 0;

/** Ошибка API: ответ с проблемой RFC 9457 или отказ сети. */
export class ApiError extends Error {
  /**
   * @param {number} status код состояния; 0 — отказ сети или предел времени
   * @param {{type?: string, title?: string, detail?: string, request_id?: string,
   *          errors?: Array<{field: string, message: string}>}} problem тело проблемы
   */
  constructor(status, problem = {}) {
    super(problem.detail ?? problem.title ?? `HTTP ${status}`);
    this.name = 'ApiError';
    this.status = status;
    this.type = problem.type ?? 'unknown';
    this.title = problem.title ?? '';
    this.detail = problem.detail ?? '';
    this.requestId = problem.request_id ?? '';
    /** Ошибки проверки у полей (только 422 с массивом errors). */
    this.fields = Array.isArray(problem.errors) ? problem.errors : [];
  }

  /** Текст для пользователя: по виду проблемы, не по detail. */
  get userMessage() {
    return USER_MESSAGES[this.type] ?? (this.title || 'Что-то пошло не так');
  }

  /** Повтор имеет смысл для сети, предела времени, 429 и 5xx; 4xx повторит то же. */
  get isRetryable() {
    return this.status === NETWORK_STATUS || this.status === 429 || this.status >= 500;
  }
}

/** Ответ не соответствует схеме описания API: дефект видно разработчику, не скрывать. */
export class ContractError extends Error {
  /**
   * @param {string} schema имя схемы, по которой проверяли
   * @param {Array<unknown> | null} errors что именно не сошлось (ajv errors)
   */
  constructor(schema, errors) {
    super(`Ответ не соответствует схеме ${schema}`);
    this.name = 'ContractError';
    this.schema = schema;
    this.errors = errors ?? [];
  }

  get userMessage() {
    return 'Сервер прислал данные в неожиданном виде. Сообщите о проблеме администратору.';
  }

  get isRetryable() {
    return false;
  }

  get requestId() {
    return '';
  }
}
