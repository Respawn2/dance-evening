"""Registrations in memory. Doubles the real repository since ЛР 4.

Реальная (PostgreSQL) с ЛР 4А; эта остаётся для быстрых тестов сценария:
микросекунды против миллисекунд (стратегия тестирования, ЛР 5).
Методы асинхронные, как у порта: дубль подписан под тот же поведение.
"""

import dataclasses

from evenings.domain.models import (
    EveningId,
    Registration,
    RegistrationId,
    RegistrationStatus,
    UserId,
)


class InMemoryRegistrationRepository:
    """Storage in memory. A fresh instance per test gives a known initial state."""

    def __init__(self) -> None:
        self._registrations: list[Registration] = []
        self._places: dict[EveningId, int] = {}

    async def add(self, registration: Registration) -> None:
        # Номер места, как в базе: следующий по счёту (place_no из INSERT)
        evening_id = registration.evening_id
        self._places[evening_id] = self._places.get(evening_id, 0) + 1
        self._registrations.append(
            dataclasses.replace(registration, place_no=self._places[evening_id])
        )

    async def get(self, registration_id: RegistrationId) -> Registration | None:
        return next((r for r in self._registrations if r.id == registration_id), None)

    async def update(self, registration: Registration) -> None:
        for index, existing in enumerate(self._registrations):
            if existing.id == registration.id:
                self._registrations[index] = registration
                return

    async def attendance(self, evening_id: EveningId) -> list[tuple[str, str]]:
        return [
            (str(r.user_id), r.dance_role.value)
            for r in self._registrations
            if r.evening_id == evening_id
            and r.status in (RegistrationStatus.ACTIVE, RegistrationStatus.CONFIRMED)
        ]

    async def list_active(self, evening_id: EveningId) -> list[Registration]:
        return [
            r
            for r in self._registrations
            if r.evening_id == evening_id
            and r.status in (RegistrationStatus.ACTIVE, RegistrationStatus.CONFIRMED)
        ]

    async def find_active(self, evening_id: EveningId, user_id: UserId) -> Registration | None:
        return next(
            (
                registration
                for registration in self._registrations
                if registration.evening_id == evening_id
                and registration.user_id == user_id
                and registration.status is RegistrationStatus.ACTIVE
            ),
            None,
        )

    async def count_active(self, evening_id: EveningId) -> int:
        return sum(
            1
            for registration in self._registrations
            if registration.evening_id == evening_id
            and registration.status is RegistrationStatus.ACTIVE
        )

    async def list_by_user(self, user_id: UserId) -> list[Registration]:
        """Как в базе: свежие сверху, при равном времени — поздние вставки первыми."""
        mine = [r for r in self._registrations if r.user_id == user_id]
        return sorted(mine, key=lambda r: (r.created_at, r.place_no), reverse=True)
