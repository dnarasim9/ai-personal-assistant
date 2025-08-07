"""Pydantic v2 schemas for API request/response validation."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)
    timezone: str = "America/Los_Angeles"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    timezone: str
    working_hours_start: int
    working_hours_end: int


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = None


class ToolCallInfo(BaseModel):
    tool_name: str
    arguments: dict
    result: str | None = None


class ChatResponse(BaseModel):
    reply: str
    conversation_id: str
    tool_calls: list[ToolCallInfo] = []
    suggestions: list[TimeSlotSuggestion] | None = None


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

class CreateEventRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    start: datetime
    end: datetime
    description: str = ""
    location: str = ""


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uid: str
    title: str
    start: datetime
    end: datetime
    description: str = ""
    location: str = ""


class TimeSlotSuggestion(BaseModel):
    start: datetime
    end: datetime
    score: float = Field(..., ge=0.0, le=10.0)
    reason: str = ""


# ---------------------------------------------------------------------------
# Reminders
# ---------------------------------------------------------------------------

class CreateReminderRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    due_date: datetime | None = None


class ReminderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uid: str
    title: str
    due_date: datetime | None = None
    completed: bool = False


# ---------------------------------------------------------------------------
# Memory / Preferences
# ---------------------------------------------------------------------------

class UpdatePreferencesRequest(BaseModel):
    timezone: str | None = None
    working_hours_start: int | None = Field(None, ge=0, le=23)
    working_hours_end: int | None = Field(None, ge=0, le=23)


# Fix forward reference
ChatResponse.model_rebuild()
