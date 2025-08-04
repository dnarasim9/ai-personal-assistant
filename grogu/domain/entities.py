"""Domain entities — pure data structures with no framework dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class IntentType(str, Enum):
    CREATE_EVENT = "create_event"
    READ_EVENTS = "read_events"
    CREATE_REMINDER = "create_reminder"
    READ_REMINDERS = "read_reminders"
    SUGGEST_SLOTS = "suggest_slots"
    GENERAL_CHAT = "general_chat"


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------


@dataclass
class User:
    email: str
    name: str
    hashed_password: str
    id: str = ""
    timezone: str = "America/Los_Angeles"
    working_hours_start: int = 9
    working_hours_end: int = 17
    created_at: datetime = field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------


@dataclass
class CalendarEvent:
    title: str
    start: datetime
    end: datetime
    description: str = ""
    location: str = ""
    uid: str = ""
    calendar_name: str = ""


@dataclass
class TimeSlot:
    start: datetime
    end: datetime
    score: float = 1.0

    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() / 60)


# ---------------------------------------------------------------------------
# Reminders
# ---------------------------------------------------------------------------


@dataclass
class Reminder:
    title: str
    due_date: datetime | None = None
    completed: bool = False
    uid: str = ""
    list_name: str = ""
    description: str = ""
    priority: int = 3  # 1 (low) to 5 (high)


# ---------------------------------------------------------------------------
# Conversation
# ---------------------------------------------------------------------------


@dataclass
class Message:
    role: MessageRole
    content: str
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Conversation:
    id: str
    user_id: str
    messages: list[Message] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Memory
# ---------------------------------------------------------------------------


@dataclass
class MemoryEntry:
    user_id: str
    key: str
    value: Any
    updated_at: datetime = field(default_factory=datetime.utcnow)
