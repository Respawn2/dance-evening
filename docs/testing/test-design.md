# Проектирование тестов по техникам

Утверждения взяты из критериев приёмки (`AC-…`), не из кода.

## § 1. Классы эквивалентности

| Вход | Классы | Тест |
| --- | --- | --- |
| Длительность вечера | < 30 мин; 30 мин–12 ч; > 12 ч | `test_evening_duration` (правила) |
| Вместимость | 0; 1–1000; > 1000 | `test_evening_capacity` |
| Роль в паре | танцевальный вечер: leader/follower/none; нетанцевальный: только none | `test_role_allowed` / `test_role_is_rejected_for_non_dance_evening` |

## § 2. Граничные значения

| Граница | Случаи | Тест |
| --- | --- | --- |
| Длительность 30 мин и 12 ч | ровно граница → успех; 29 мин и 12:01 → отказ | в `test_registration_rules` |
| Вместимость = числу активных записей | последний место → 201; следующее → 409 | `test_capacity_is_enforced` (evening-4, вместимость 1) |
| Лимит афиши | 1 и 100 → 200; 101 → 422 | контракт: `Query(ge=1, le=100)` |

## § 3. Таблица решений: прекращение записи (FR-05/FR-21)

| Роль | Владелец | Причина | Состояние | Ожидание | Тест |
| --- | --- | --- | --- | --- | --- |
| visitor | да | — | active | 201 cancelled | `test_cancel_registration` |
| visitor | да | — | cancelled | 409 not-active | (ЛР 5 доп.) |
| visitor | нет | — | active | 404 | `test_other_registration_is_absent` |
| organizer | нет | есть | active | 201 withdrawn | (ЛР 5 доп.) |
| organizer | нет | нет | active | 422 reason-required | (ЛР 5 доп.) |
| organizer | да | есть | active | 201 withdrawn | (ЛР 5 доп.) |
| visitor | да | — | вечер начался | 409 started | покрытие `require_evening_open` |

## § 4. Переходы состояний записи

Допустимые: active→confirmed, active→cancelled, active→withdrawn,
active→arrived, active→no_show, confirmed→arrived, confirmed→no_show.
Недопустимые (проверяются отрицательно): cancelled→active,
withdrawn→cancelled, arrived→cancelled, no_show→arrived.

| Переход | Тест |
| --- | --- |
| active→cancelled (visitor) | `test_cancel_registration` |
| cancelled→cancelled повтор | 409 `registration-not-active` |
| cancelled→arrived | 409 (транзакция атомарна) |

## § 5. Критерии приёмки

Каждый `AC-04.x` и `AC-21.x` отображён на тест; сверка — матрицей
прослеживаемости (`docs/traceability.md`), пустых колонок проверки
для `Must` нет.
