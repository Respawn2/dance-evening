// Названия значений перечислений для экранов.
//
// Категории, состояния вечера и состояния записи — расширяемые перечисления:
// сервер может добавить значение, о котором эта сборка клиента не знает.
// Незнакомое значение не ломает экран: берётся общее название или само значение.

/** Категории вечеров; порядок — как в фильтре афиши. */
export const CATEGORY_LABELS = Object.freeze({
  dance: 'Танцевальный вечер',
  standup: 'Стендап',
  quiz: 'Квиз',
  concert: 'Концерт',
  games: 'Игры',
});

/** Состояния вечера; анонсированный не помечается — это обычный случай. */
export const EVENING_STATUS_LABELS = Object.freeze({
  cancelled: 'Отменён',
});

// Названия согласуются со словом «запись», а не с человеком в записи
export const REGISTRATION_STATUS_LABELS = Object.freeze({
  active: 'Действует',
  confirmed: 'Подтверждена',
  cancelled: 'Отменена',
  withdrawn: 'Снята',
  arrived: 'Посещение',
  no_show: 'Неявка',
});

export const ROLE_LABELS = Object.freeze({
  leader: 'Ведущий',
  follower: 'Ведомая',
});

/** Статусы, в которых запись занимает место: те же, что `_ACTIVE` на сервере. */
export const LIVE_STATUSES = Object.freeze(['active', 'confirmed']);

export function categoryLabel(category) {
  return CATEGORY_LABELS[category] ?? 'Вечер';
}

export function eveningStatusLabel(status) {
  return EVENING_STATUS_LABELS[status] ?? status;
}

export function registrationStatusLabel(status) {
  return REGISTRATION_STATUS_LABELS[status] ?? status;
}

export function roleLabel(role) {
  return ROLE_LABELS[role] ?? role;
}

/** Запись действует: занимает место, её можно отменить. */
export function isLiveRegistration(status) {
  return LIVE_STATUSES.includes(status);
}
