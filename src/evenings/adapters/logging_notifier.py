"""Writes a structured event. Replaced by a real channel in ЛР 6А."""

import structlog

from evenings.domain.models import RegistrationId, UserId


class LoggingNotifier:
    """Честная заглушка на период, когда настоящего канала оповещений нет.

    Метод асинхронный (ЛР 4А): настоящий канал — внешняя система, доставка
    займёт время; сценарий уже ждёт его вместе с хранилищем.
    """

    async def registration_created(self, user_id: UserId, registration_id: RegistrationId) -> None:
        await structlog.get_logger().ainfo(
            "registration_created_notified",
            user_id=user_id,
            registration_id=registration_id,
        )
