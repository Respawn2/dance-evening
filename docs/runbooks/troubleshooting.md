# Инструкция: разбор неполадок

Каждая запись: признак → что проверить по порядку → что делать.
Команды `docker compose` выполняются на стенде из каталога `~/evenings`.

## 1. Сервис не запускается

**Признак**: `/health` не отвечает — контейнер `api` перезапускается
или не создан вовсе, потому что отказала сама команда `docker compose`.

    docker compose -f compose.prod.yaml ps
    docker compose -f compose.prod.yaml logs --tail=50 api

| Что видно | Причина | Что делать |
| --- | --- | --- |
| `required variable … is missing a value` — в выводе самой команды, контейнер не создан | В `.env` на стенде нет переменной с `:?` | Проверить секреты среды `staging`; повторить `Deploy` — он пересоздаст `.env` |
| `ValidationError` в журнале `api` | Переменная задана, но значение неверного вида | Проверить значение в секретах; повторить `Deploy` |
| `port is already allocated` в выводе `up -d` | Порт 8080 на стенде занят | `docker ps --filter publish=8080`, `ss -ltn 'sport = :8080'`; остановить лишнее |
| `Connection refused` к базе | База не поднялась | Журнал `db`; проверить том |
| `exec … no such file or directory` | Неверная команда запуска | Проверить `command` в Compose |
| Ничего, контейнер сразу выходит | Нехватка памяти по пределу | `docker inspect` → `OOMKilled: true`; поднять предел |

Строк `The lockfile … needs to be updated` в журнале службы не бывает:
`uv` в образе нет. Это неполадка сборки: так отвечает `uv sync --locked`,
если `uv.lock` не согласован с `pyproject.toml`. Лечится `uv lock`,
коммитом `uv.lock` и новой сборкой.

## 2. Сервис отвечает медленно

    curl -s -o /dev/null -w "%{time_total}\n" "$STAND_URL/v1/evenings"
    docker stats --no-stream

| Что видно | Причина | Что делать |
| --- | --- | --- |
| Процессор у `api` на пределе | Предел мал либо нагрузка выросла | Поднять предел; замер из ЛР 5 |
| Процессор у `db` на пределе | Запрос без индекса | `EXPLAIN ANALYZE`, см. `data-notes.md` |
| В журнале `cache_unavailable` | Кеш недоступен, всё идёт в базу | Проверить службу `cache` |
| Ровно, но медленно | Исчерпан пул соединений | Журнал: `TimeoutError` при получении соединения |

## 3. Оповещения не приходят

См. `runbooks/async.md`. Коротко: очереди, потребители, очередь отказов.
На стенде письма ловит `mailpit`, порт которого не опубликован; адрес —
`SMTP_HOST`/`SMTP_PORT` в `.env`. Пришедшие письма:

    docker compose -f compose.prod.yaml exec api python -c \
      "import urllib.request; print(urllib.request.urlopen('http://mailpit:8025/api/v1/messages').read()[:500])"

## 4. Место на диске кончилось

    df -h
    docker system df

| Что занимает | Что делать |
| --- | --- |
| Старые образы | `docker image prune -a --filter "until=168h"` |
| Остановленные контейнеры | `docker container prune` |
| **Тома** | **Не удалять не разобравшись**: там данные базы |
| Журналы контейнеров | Задать предел: `logging.options.max-size` |

**`docker system prune -a --volumes` на стенде не выполнять**: удалит
данные базы.

## 5. Развёрнута не та версия

    curl -s "$STAND_URL/version"
    docker compose -f compose.prod.yaml images
    grep IMAGE_TAG .env
    tail -5 docs/runbooks/deployment-log.md

| Причина | Что делать |
| --- | --- |
| Ручной `up -d` после ручного отката: `.env` вернул метку отменённой версии | Развернуть нужную метку через `Deploy` |
| Ручной запуск с `IMAGE_TAG=latest` | Развернуть по метке `sha-…` через `Deploy`: `latest` он не принимает |
| `pull` не выполнился | Повторить `Deploy`; шаг проверки сравнит `/version` с меткой |
| Два развёртывания одновременно | Проверить ограничение одновременности в конвейере |
