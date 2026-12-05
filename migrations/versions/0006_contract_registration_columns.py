"""contract: drop old withdrawal columns

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-29

Сжатие по приёму «расширяй-затем-сжимай» (выпуск 0.9.2). Применяется
отдельным запросом на слияние после того, как выпуск 0.9.1 (переключение
чтения) развёрнут и проверен: между применением схемы и обновлением кода
есть промежуток, в котором работает старая версия кода, и удаление колонки
в том же шаге, где появилась новая таблица, сделало бы этот промежуток
отказом.
"""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    # Причина и автор снятия теперь в registration_status_changes (0005);
    # ограничение И-9 проверяет registration_status_changes_withdrawn_has_reason.
    # Момент прекращения/отметки — changed_at последней записи истории.
    op.execute("ALTER TABLE registrations DROP CONSTRAINT registrations_withdrawn_has_reason")
    op.execute("ALTER TABLE registrations DROP COLUMN withdraw_reason")
    op.execute("ALTER TABLE registrations DROP COLUMN withdrawn_by")
    op.execute("ALTER TABLE registrations DROP COLUMN ended_at")


def downgrade() -> None:
    """Partial rollback: the schema returns, the data does not.

    Значения восстанавливаются из registration_status_changes, где возможно:
    для каждой записи берётся последнее изменение на 'cancelled' или
    'withdrawn' — у снятой записи причина и автор вернутся, у отменённой
    только момент. Изменения, записанные после 0005 и не имеющие
    соответствия в старых колонках (подтверждения, отметки прихода и
    неявки, повторные прекращения), теряются. Задокументировано осознанно:
    именно поэтому удаление колонок и было отдельным выпуском.
    """
    op.execute("ALTER TABLE registrations ADD COLUMN withdraw_reason text")
    op.execute(
        "ALTER TABLE registrations ADD COLUMN withdrawn_by uuid"
        " REFERENCES users(id) ON DELETE SET NULL"
    )
    op.execute("ALTER TABLE registrations ADD COLUMN ended_at timestamptz")
    # Момент прекращения или отметки: последнее изменение любого завершающего
    # перехода — иначе ограничение registrations_ended_consistent не выполнится
    # для записей со статусом arrived и no_show
    op.execute("""
        UPDATE registrations r
           SET ended_at = c.changed_at
          FROM (
            SELECT DISTINCT ON (registration_id) registration_id, changed_at
              FROM registration_status_changes
             WHERE to_status IN ('cancelled', 'withdrawn', 'arrived', 'no_show')
             ORDER BY registration_id, changed_at DESC
          ) AS c
         WHERE c.registration_id = r.id
    """)
    # Причина и автор снятия: последнее изменение на 'cancelled' или 'withdrawn'
    op.execute("""
        UPDATE registrations r
           SET withdraw_reason = c.reason,
               withdrawn_by    = c.changed_by
          FROM (
            SELECT DISTINCT ON (registration_id)
                   registration_id, reason, changed_by
              FROM registration_status_changes
             WHERE to_status IN ('cancelled', 'withdrawn')
             ORDER BY registration_id, changed_at DESC
          ) AS c
         WHERE c.registration_id = r.id
    """)
    op.execute("""
        ALTER TABLE registrations ADD CONSTRAINT registrations_withdrawn_has_reason
            CHECK (
                status <> 'withdrawn'
                OR (withdraw_reason IS NOT NULL AND length(trim(withdraw_reason)) > 0)
            )
    """)
