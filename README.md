# Вечера

[![Проверки](https://github.com/USERNAME/dance-evening/actions/workflows/checks.yml/badge.svg)](https://github.com/USERNAME/dance-evening/actions/workflows/checks.yml)

Вертикальная CRM для организаторов танцевальных и развлекательных вечеров:
панель организатора, запись через публичную ссылку вечера без переписки,
автоматический баланс ведущих и ведомых с динамической ценой, списки на входе,
аналитика после вечера. Публичная афиша города — фаза 2 (пивот 0.6.0,
[docs/pivot-notes.md](docs/pivot-notes.md)).

Учебный проект по дисциплине «Технологии разработки программных систем»
(ОмГТУ, 09.03.01). Выполняется в одиночку, по облегчённому процессу.

Название репозитория (dance-evening) историческое: проект начинался с танцевальных
вечеров и прошёл пивот от агрегатора к CRM для их организаторов.

## Принцип

Система не существует на самом мероприятии. Всё взаимодействие — до входа и после
выхода.

## Как запустить

### Требования

- Python 3.13 — ставится командой `uv python install` по файлу `.python-version`
- [uv](https://docs.astral.sh/uv/) — менеджер зависимостей
- Docker с Compose — для базы данных
- Node.js 22 — для клиентского приложения (`frontend/`)

### Локально

```bash
uv sync                      # поставить зависимости по uv.lock
cp .env.example .env         # создать локальную конфигурацию
docker compose up -d db      # поднять только базу данных
uv run alembic upgrade head  # применить миграции (схема ЛР 4А)
psql "$DATABASE_URL" -f seeds/01_users.sql -f seeds/02_evenings.sql  # данные для разработки
uv run python -m evenings    # запустить сервис
```

Сервис доступен на `<http://localhost:8080>`, описание API — на
`<http://localhost:8080/docs>`. Схема и данные переживают перезапуск сервиса
(NFR-04): повторный запуск миграций и сидов не требуется — и то и другое
идемпотентно.

Открытые операции без маркера — афиша и состав «Кто идёт» (в сидах есть вечера
`eeeeeeee-0000-4000-8000-000000000001` «Бачата в баре „Ленинград“» и `…0002`
«Квиз-вечер»):

```bash
curl -s localhost:8080/v1/evenings | head -c 300
curl -s localhost:8080/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/attendance
```

Запись требует маркера: готовая последовательность запросов (вход, запись
с ключом идемпотентности, «Мои записи», отмена) — в файле
[docs/api/examples/create-registration.http](docs/api/examples/create-registration.http).

### Клиентское приложение

Приложение на Vue (ЛР 8): афиша с фильтром по категории, страница вечера
с составом «Кто идёт», запись с ролью в паре, «Мои записи» и отмена.

```bash
cd frontend
npm ci
npm run dev                  # http://localhost:5173; /api перенаправляется на :8080
```

Собранный клиент раздаёт nginx — седьмая служба окружения:

```bash
docker compose up -d --build
curl -s localhost:3001/api/v1/evenings | head -c 200   # перенаправление на API работает
curl -sI localhost:3001 | grep -i x-frame-options      # заголовки защиты
```

Подробности — в [frontend/README.md](frontend/README.md).

### Полностью в контейнерах

```bash
docker compose up -d --build
curl <http://localhost:8080/health>
```

### Тесты

```bash
uv run pytest tests/unit tests/contract   # быстрый прогон: < 1 с, без базы
uv run pytest                             # весь набор (~3 с с базой на :5433)
uv run pytest tests/integration          # только PostgreSQL
uv run pytest tests/unit --cov=src/evenings --cov-branch --cov-fail-under=70
```

Клиентская часть — три уровня, все из каталога `frontend/`:

```bash
npm run test                                                   # компонентные, без сервиса
API_BASE_URL=http://localhost:8080 npm run test:contract       # против работающего сервиса
BASE_URL=http://localhost:3001 npm run test:e2e                # сквозные, против nginx
BASE_URL=http://localhost:3001 npm run test:a11y               # доступность (axe)
```

Интеграционные тесты изолированы откатом транзакции: пересоздавать базу на каждый
прогон не нужно. Адрес базы им сообщается переменной `INTEGRATION_DATABASE_URL`
(по умолчанию `postgresql://evenings@127.0.0.1:5433/evenings` — как в compose).

### Планы запросов

```bash
uv run python scripts/query_plans.py   # заполняет объём (50 000 вечеров) и
                                      # снимает EXPLAIN в docs/architecture/query-plans.md
```

### Проверки качества

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src/
```

## Конфигурация

| Переменная | Обязательна | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `DATABASE_URL` | да | — | Адрес PostgreSQL |
| `USE_DATABASE` | нет | `true` | `false` — хранилище в памяти: быстрые тесты и запуск без базы |
| `PORT` | нет | `8080` | Порт сервиса |
| `LOG_LEVEL` | нет | `info` | `debug` / `info` / `warning` / `error` |
| `ENVIRONMENT` | нет | `development` | `development` / `test` / `production`; вне разработки журнал — JSON |
| `APP_VERSION` | нет | `0.0.0-dev` | Подставляется при сборке образа |

Сервис **не стартует**, если `DATABASE_URL` не задана или в `.env` встретилось
неизвестное имя переменной. Опечатка в имени переменной окружения
(`compose.yaml`, оболочка) **не** обнаруживается — сверяйте имена с этой
таблицей.

## Документы

| Файл | Что внутри |
| --- | --- |
| [docs/architecture/overview.md](docs/architecture/overview.md) | **Начните отсюда**: что за система, из чего состоит, какие решения приняты |
| [docs/pivot-notes.md](docs/pivot-notes.md) | Причины пивота 0.6.0: агрегатор → CRM для организатора |
| [docs/requirements.md](docs/requirements.md) | Стороны, требования с критериями приёмки, атрибуты качества, приоритизация |
| [docs/traceability.md](docs/traceability.md) | Матрица: требование → решение → код → проверка |
| [docs/adr/README.md](docs/adr/README.md) | Журнал архитектурных решений |
| [docs/domain/event-storming.md](docs/domain/event-storming.md) | Модель предметной области: события, контексты, агрегаты, единый язык |
| [docs/architecture/async-decisions.md](docs/architecture/async-decisions.md) | Решения по асинхронному взаимодействию (ЛР 6А) |
| [docs/architecture/deployment-notes.md](docs/architecture/deployment-notes.md) | Три числа образа, уязвимости, откат (ЛР 6Б) |
| [docs/runbooks/async.md](docs/runbooks/async.md) | Инструкция: асинхронная часть |
| [docs/runbooks/deploy.md](docs/runbooks/deploy.md) | Инструкция: развёртывание и откат |
| [docs/runbooks/troubleshooting.md](docs/runbooks/troubleshooting.md) | Инструкция: разбор неполадок |
| [docs/architecture/README.md](docs/architecture/README.md) | Диаграммы: контекст, контейнеры, сценарий, модель данных |
| [docs/architecture/data-notes.md](docs/architecture/data-notes.md) | ЛР 4А: расхождения схемы с моделью, планы запросов, расширяй-затем-сжимай |
| [docs/api/resources.md](docs/api/resources.md) | Ресурсы и операции REST API |
| [docs/api/consumer-expectations.md](docs/api/consumer-expectations.md) | Ожидания потребителя: что клиент ждёт от API и что не использует (ЛР 8) |
| [frontend/README.md](frontend/README.md) | Клиентское приложение: устройство, команды, решения |
| [docs/customer-journey-map.md](docs/customer-journey-map.md) | Карты пути клиента: боли и возможности |
| [docs/user-story-map.md](docs/user-story-map.md) | Карта историй, позвоночник MVP, бэклог MoSCoW |
| [docs/roadmap.md](docs/roadmap.md) | Вехи семестра и правила сдачи курса |
| [docs/gantt.md](docs/gantt.md) | План по неделям с параллельными работами, контрольные точки |
| [docs/validation.md](docs/validation.md) | План валидации гипотезы: интервью с организаторами |
| [docs/process.md](docs/process.md) | Процесс: зоны ответственности, DoR/DoD, ритм |
| [docs/pipeline.md](docs/pipeline.md) | Конвейер проверок, ветвление, защита main |
| [docs/testing/strategy.md](docs/testing/strategy.md) | Стратегия тестирования: уровни, техники, пороги, границы (ЛР 5) |
| [CHANGELOG.md](CHANGELOG.md) | Журнал изменений |

## Разработка

Изменения попадают в main только через pull request со squash merge и зелёными
проверками конвейера. Ветки короткоживущие и называются по лабораторным:
`feature/lr4-data`, `feature/lr5-quality`, `docs/…`, `ci/…`, `fix/…` от свежего
main; сообщения коммитов — Conventional Commits. Те же проверки запускаются
и локально. Подробности: [docs/pipeline.md](docs/pipeline.md).
Процесс и DoD — [docs/process.md](docs/process.md).
