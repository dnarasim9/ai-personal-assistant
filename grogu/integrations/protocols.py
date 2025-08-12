"""Protocol interfaces for calendar and reminders integrations."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from grogu.domain.entities import CalendarEvent, Reminder


@runtime_checkable
class CalendarClient(Protocol):
    """Protocol for calendar client implementations."""

    async def connect(self) -> None:
        """Establish connection to calendar service."""
        ...

    async def get_events(
        self,
        start: datetime,
        end: datetime,
        calendar_name: str | None = None,
    ) -> list[CalendarEvent]:
        """Get events within a date range."""
        ...

    async def create_event(
        self,
        event: CalendarEvent,
        calendar_name: str | None = None,
    ) -> str:
        """Create a new event and return its UID."""
        ...

    async def delete_event(self, uid: str) -> bool:
        """Delete an event by UID."""
        ...


@runtime_checkable
class RemindersClient(Protocol):
    """Protocol for reminders client implementations."""

    async def connect(self) -> None:
        """Establish connection to reminders service."""
        ...

    async def get_reminders(
        self,
        list_name: str | None = None,
        include_completed: bool = False,
    ) -> list[Reminder]:
        """Get reminders from a list."""
        ...

    async def create_reminder(
        self,
        reminder: Reminder,
        list_name: str | None = None,
    ) -> str:
        """Create a new reminder and return its UID."""
        ...

    async def complete_reminder(self, uid: str) -> bool:
        """Mark a reminder as completed."""
        ...
