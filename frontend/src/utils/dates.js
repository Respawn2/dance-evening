// Даты и суммы для экранов.
//
// Время — по UTC, как в примерах API: у вечера нет поля часового пояса
// площадки, и время браузера показывало бы «01:00» для вечера, назначенного
// на 20:00. Подпись «время по UTC» стоит под расписанием; запрос на поле
// часового пояса записан в docs/api/consumer-expectations.md.

const DATE = new Intl.DateTimeFormat('ru-RU', {
  weekday: 'short',
  day: 'numeric',
  month: 'long',
  timeZone: 'UTC',
});

const TIME = new Intl.DateTimeFormat('ru-RU', {
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'UTC',
});

/** «пт, 15 ноября» — дата начала вечера в календаре сервера (UTC). */
export function formatDate(iso) {
  return DATE.format(new Date(iso));
}

/** «20:00» — время начала вечера. */
export function formatTime(iso) {
  return TIME.format(new Date(iso));
}

/** «сб, 15 ноября, 20:00» — начало вечера; конца у записи нет. */
export function formatStart(iso) {
  return `${formatDate(iso)}, ${formatTime(iso)}`;
}

/** «сб, 15 ноября, 20:00–23:00». */
export function formatInterval(startsAt, endsAt) {
  return `${formatStart(startsAt)}–${formatTime(endsAt)}`;
}

/** «700 ₽». */
export function formatPrice(rub) {
  return new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency: 'RUB',
    maximumFractionDigits: 0,
  }).format(rub);
}

/** Вечер уже начался: интервал полуоткрытый, как на сервере (AC-05.2). */
export function hasStarted(iso, now = new Date()) {
  return new Date(iso) <= now;
}
