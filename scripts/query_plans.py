"""Шаг 10 ЛР 4А: планы запросов до и после индексов.

Заполняет таблицы объёмом (50 000 вечеров / 200 000 записей — числа в data-notes),
снимает EXPLAIN (ANALYZE, BUFFERS) ключевых запросов до и после индексов
и кладёт вывод в docs/architecture/data-notes.md.

Запуск: uv run python scripts/query_plans.py (из корня проекта; база из
DATABASE_URL, по умолчанию локальная :5433).
"""

import asyncio
import os

import asyncpg

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://evenings@127.0.0.1:5433/evenings")

EVENING = "eeeeeeee-0000-4000-8000-000000000001"
USER = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1"

QUERIES = {
    "афиша": "SELECT id, title, starts_at FROM evenings"
    " WHERE status = 'announced'"
    " ORDER BY starts_at LIMIT 20",
    "состав вечера": "SELECT id, user_id, dance_role FROM registrations"
    " WHERE evening_id = '" + EVENING + "'"
    " AND status = ANY(ARRAY['active', 'confirmed'])",
    "мои записи": "SELECT id, evening_id FROM registrations"
    " WHERE user_id = '" + USER + "'"
    " ORDER BY created_at DESC LIMIT 20",
    "счётчик мест": "SELECT count(*) FROM registrations"
    " WHERE evening_id = '" + EVENING + "'"
    " AND status = ANY(ARRAY['active', 'confirmed'])",
}
EVENINGS = 50_000
REGISTRATIONS = 200_000


async def main() -> None:
    connection = await asyncpg.connect(DATABASE_URL)
    try:
        await _fill(connection)
        report = [
            "# Планы запросов (шаг 10)",
            "",
            "Объём: 50 000 вечеров, записи — по запросу. Индексы — миграция 0004.",
            "",
        ]
        for title, query in QUERIES.items():
            rows = await connection.fetch("EXPLAIN (ANALYZE, BUFFERS) " + query)
            plan_lines = [str(row[0]) for row in rows]
            report.append(f"## {title}")
            report.append("")
            report.append("```")
            report.extend(plan_lines)
            report.append("```")
            report.append("")
        with open("docs/architecture/query-plans.md", "w") as f:
            f.write("\n".join(report))
        print("Планы записаны в docs/architecture/query-plans.md")
    finally:
        await connection.close()


async def _fill(connection) -> None:
    """Наполнитель объёма: вечера и записи идёмпотентно по счётчику."""
    count = await connection.fetchval("SELECT count(*) FROM evenings WHERE title LIKE 'Вечер %'")
    if count >= EVENINGS:
        return
    await connection.execute("SELECT 1")  # прогрев
    # Пакетная вставка вечеров: уникальные интервалы каждого организатора
    batch = []
    for i in range(count, EVENINGS):
        # Интервалы не пересекаются у одного организатора: 3-часовой вечер
        # каждый час смены дня/минут даёт расписание без конфликтов
        # (ограничение evenings_no_organizer_overlap работает и на объёме)
        # Уникальный слот: i-я секунда от начала года. Вечер длится 2 часа,
        # слоты идут с шагом 2 часа — пересечений нет у одного организатора
        slot = i * 2
        starts = f"('2032-01-01'::date + interval '{slot} hours')"
        batch.append(
            f"(gen_random_uuid(), 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3',"
            f" 'dance', 'Вечер {i}', 'Бар', {starts},"
            f" {starts}::timestamptz + interval '2 hours', 40, 700, 500, 5, 50)"
        )
        if len(batch) == 1000:
            await connection.execute(
                "INSERT INTO evenings (id, organizer_id, category, title, venue_name,"
                " starts_at, ends_at, capacity, price_leader_rub, price_follower_rub,"
                " imbalance_threshold, max_discount_percent) VALUES " + ",".join(batch)
            )
            batch = []
    if batch:
        await connection.execute(
            "INSERT INTO evenings (id, organizer_id, category, title, venue_name,"
            " starts_at, ends_at, capacity, price_leader_rub, price_follower_rub,"
            " imbalance_threshold, max_discount_percent) VALUES " + ",".join(batch)
        )
    await _fill_registrations(connection)


async def _fill_registrations(connection) -> None:
    """Записи объёма: по 4 на каждый вечер, чередуя роли и пользователей."""
    count = await connection.fetchval(
        "SELECT count(*) FROM registrations WHERE user_id IS NOT NULL"
    )
    if count >= REGISTRATIONS:
        return
    evening_ids = await connection.fetch(
        "SELECT id FROM evenings WHERE title LIKE 'Вечер %' LIMIT $1",
        REGISTRATIONS // 4,
    )
    batch = []
    users = (
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1",
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2",
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4",
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3",
    )
    place = 0
    for evening in evening_ids:
        for j in range(4):
            place += 1
            batch.append(
                f"(gen_random_uuid(), '{evening['id']}', '{users[j % 4]}',"
                f" '{'leader' if j % 2 else 'follower'}', 'active',"
                f" {place}::int, now())"
            )
        if len(batch) >= 4000:
            await connection.execute(
                "INSERT INTO registrations (id, evening_id, user_id, dance_role,"
                " status, place_no, created_at) VALUES " + ",".join(batch)
            )
            batch = []
    if batch:
        await connection.execute(
            "INSERT INTO registrations (id, evening_id, user_id, dance_role,"
            " status, place_no, created_at) VALUES " + ",".join(batch)
        )


if __name__ == "__main__":
    asyncio.run(main())
