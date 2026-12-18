"""indexes

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-26

Индексы созданы под конкретные запросы, у каждого — комментарий с запросом:
без него через полгода нельзя решить, можно ли индекс удалить.
Планы запросов проверены EXPLAIN ANALYZE на объёме (шаг 10,
docs/architecture/data-notes.md).
"""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    # Афиша (FR-01): анонсированные вечера по дате, ближайшие сверху.
    # Частичный: отменённые вечера в афише не участвуют, и индекс без них меньше.
    op.execute("""
        CREATE INDEX evenings_announced_start_idx
            ON evenings (starts_at)
            WHERE status = 'announced'
    """)

    # Состав «Кто идёт» (FR-06), счётчик занятых мест (AC-04.2, AC-04.3)
    # и список на входе (FR-08): все запросы о записях вечера идут по evening_id.
    op.execute("""
        CREATE INDEX registrations_evening_idx
            ON registrations (evening_id)
    """)

    # «Мои записи, свежие сверху» — чтение своих записей (FR-04, страница
    # посетителя). До появления операции в ЛР 4Б индекс ждёт свой запрос.
    op.execute("""
        CREATE INDEX registrations_user_recent_idx
            ON registrations (user_id, created_at DESC)
    """)

    # Отзывы вечера (FR-09): список отзывов на странице вечера.
    op.execute("""
        CREATE INDEX reviews_evening_idx
            ON reviews (evening_id, created_at DESC)
    """)

    # Поиск пересечений вечеров организатора (AC-03.6) не нуждается в
    # отдельном индексе: его строит само ограничение evenings_no_organizer_overlap
    # (GiST по organizer_id и интервалу). Первоначальный вариант этой миграции
    # содержал evenings_organizer_start_idx по (organizer_id, starts_at) —
    # план запроса его не использует (шаг 10): пересечение интервалов
    # btree-индекс не выражает. Убран до слияния; здесь оставлен комментарий-след.


def downgrade() -> None:
    op.execute("DROP INDEX reviews_evening_idx")
    op.execute("DROP INDEX registrations_user_recent_idx")
    op.execute("DROP INDEX registrations_evening_idx")
    op.execute("DROP INDEX evenings_announced_start_idx")
