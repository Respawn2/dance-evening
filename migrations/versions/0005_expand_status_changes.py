"""expand: registration status changes table

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-27

Расширение по приёму «расширяй-затем-сжимай» (выпуск 0.9.0).

Задача. У записи шесть состояний и несколько видов переходов: отмена
посетителем (FR-05), снятие организатором с причиной (FR-21, И-9),
подтверждение явки RSVP (FR-12), отметка прихода и неявки организатором
(FR-08). У каждого перехода есть автор, момент и, возможно, причина,
а пара колонок registrations.withdraw_reason / withdrawn_by описывает
только снятие. Колонка на каждый вид перехода — тупик; нужна общая таблица
изменений состояния. Колонки ended_at дублирует changed_at.

Создание таблицы обратимо. Необратимо другое: удаление старых колонок —
откат вернёт схему, но не данные, — поэтому оно идёт последним, отдельной
миграцией 0006 и отдельным выпуском 0.9.2.
"""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE registration_status_changes (
            id              uuid        PRIMARY KEY,
            registration_id uuid        NOT NULL,
            from_status     text        NOT NULL,
            to_status       text        NOT NULL,
            reason          text,
            changed_by      uuid,
            changed_at      timestamptz NOT NULL DEFAULT now(),

            CONSTRAINT registration_status_changes_registration_fk
                FOREIGN KEY (registration_id) REFERENCES registrations(id) ON DELETE CASCADE,
            CONSTRAINT registration_status_changes_changed_by_fk
                FOREIGN KEY (changed_by) REFERENCES users(id) ON DELETE SET NULL,

            CONSTRAINT registration_status_changes_from_allowed
                CHECK (from_status IN (
                    'active', 'confirmed', 'cancelled', 'withdrawn', 'arrived', 'no_show'
                )),
            CONSTRAINT registration_status_changes_to_allowed
                CHECK (to_status IN (
                    'active', 'confirmed', 'cancelled', 'withdrawn', 'arrived', 'no_show'
                )),

            -- Инвариант И-9 переезжает сюда вместе с причиной:
            -- ограничение переживёт сжатие 0006
            CONSTRAINT registration_status_changes_withdrawn_has_reason
                CHECK (to_status <> 'withdrawn' OR (
                    reason IS NOT NULL AND length(trim(reason)) > 0
                ))
        )
    """)

    # «История записи»: каждое чтение причины, автора и момента идёт
    # по registration_id
    op.execute(
        "CREATE INDEX registration_status_changes_registration_idx"
        " ON registration_status_changes (registration_id, changed_at)"
    )

    # Перенос существующих данных: ни одна причина снятия не теряется.
    # Отмеченные приходом и неявкой записи переносятся без автора:
    # колонки withdraw_reason/withdrawn_by его не хранили (FR-08 появится
    # в ЛР 4Б); reason для них NULL — ограничение И-9 их не касается.
    op.execute("""
        INSERT INTO registration_status_changes
              (id, registration_id, from_status, to_status, reason, changed_by, changed_at)
        SELECT gen_random_uuid(), id, 'active', status, withdraw_reason, withdrawn_by, ended_at
          FROM registrations
         WHERE status <> 'active'
    """)


def downgrade() -> None:
    op.execute("DROP TABLE registration_status_changes")
