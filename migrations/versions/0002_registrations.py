"""registrations: entity of the LR 2G data model

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-26

Сущность REGISTRATIONS модели данных ЛР 2Г; в ЛР 2Б — отдельный агрегат
«Запись» (domain/aggregates.md). Появляется отдельной миграцией: так выглядит
обычное добавление сущности в существующую схему — новая версия в цепочке
со своим откатом.
"""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE registrations (
            id              uuid        PRIMARY KEY,
            evening_id      uuid        NOT NULL,
            user_id         uuid        NOT NULL,
            dance_role      text        NOT NULL DEFAULT 'none',
            status          text        NOT NULL DEFAULT 'active',
            place_no        integer     NOT NULL,
            withdraw_reason text,
            withdrawn_by    uuid,
            ended_at        timestamptz,
            created_at      timestamptz NOT NULL DEFAULT now(),

            -- Вечера не удаляются (решение ЛР 2Г: запись остаётся в истории),
            -- но если удалят — части агрегата без него не существуют
            CONSTRAINT registrations_evening_fk
                FOREIGN KEY (evening_id) REFERENCES evenings(id) ON DELETE RESTRICT,
            CONSTRAINT registrations_user_fk
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            -- И-9: у снятой записи указан автор; если учётную запись организатора
            -- удалят, запись остаётся — факт снятия важнее того, кто его сделал
            CONSTRAINT registrations_withdrawn_by_fk
                FOREIGN KEY (withdrawn_by) REFERENCES users(id) ON DELETE SET NULL,

            -- И-8 ограничивает допустимые значения роли; саму обязательность
            -- роли для танцевальных вечеров база не проверяет: категория
            -- живёт в другой таблице. Проверяет агрегат (AC-04.5)
            CONSTRAINT registrations_role_allowed
                CHECK (dance_role IN ('leader', 'follower', 'none')),
            CONSTRAINT registrations_status_allowed
                CHECK (status IN (
                    'active', 'confirmed', 'cancelled', 'withdrawn', 'arrived', 'no_show'
                )),

            -- И-9: у снятой записи есть причина (AC-21.2). withdrawn_by не входит:
            -- ON DELETE SET NULL может очистить его, не нарушая сути
            CONSTRAINT registrations_withdrawn_has_reason
                CHECK (
                    status <> 'withdrawn'
                    OR (withdraw_reason IS NOT NULL AND length(trim(withdraw_reason)) > 0)
                ),

            -- ended_at — момент отмены, снятия или отметки: у действующей и
            -- подтверждённой записи его нет, у завершённых состояний — есть
            CONSTRAINT registrations_ended_consistent
                CHECK (
                    (status IN ('cancelled', 'withdrawn', 'arrived', 'no_show'))
                    = (ended_at IS NOT NULL)
                ),

            -- Место вечера положительно; заполняется хранилищем при вставке
            CONSTRAINT registrations_place_positive CHECK (place_no > 0)
        )
    """)

    # Правило «посетитель не записан на вечер повторно» (AC-04.4).
    # В ЛР 2Б признано не инвариантом агрегата: нужны другие записи.
    # Частичный уникальный индекс (не CONSTRAINT: частичный уникальный
    # ограничитель в PostgreSQL не выражается, только индекс — по имени
    # индекса код узнаёт нарушение). Действующая запись — одна; отменённая
    # и снятая повтору не мешают (AC-04.7 — после отмены можно записаться снова).
    op.execute("""
        CREATE UNIQUE INDEX registrations_active_unique
            ON registrations (evening_id, user_id)
            WHERE status IN ('active', 'confirmed')
    """)

    # Правило «запись занимает ровно одно место вечера» (AC-04.2, AC-04.3).
    # Лимит мест — COUNT, ограничением CHECK не выразить. Выражается так:
    # запись занимает номер места, у вечера места не повторяются. Состязание
    # двух одновременных запросов на последнее место ловит база: оба запроса
    # вычислят один и тот же place_no, и второй получит нарушение
    # registrations_place_unique — то есть ровно поведение AC-04.3.
    # Частичный: прекращённые записи место не занимают.
    op.execute("""
        CREATE UNIQUE INDEX registrations_place_unique
            ON registrations (evening_id, place_no)
            WHERE status IN ('active', 'confirmed', 'arrived')
    """)


def downgrade() -> None:
    op.execute("DROP TABLE registrations")
