"""Shared pytest fixtures for Grogu tests."""

from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from grogu.ai.engine import ConversationEngine
from grogu.ai.tool_registry import BaseTool, ToolRegistry
from grogu.domain.entities import (
    CalendarEvent,
    Conversation,
    Reminder,
    TimeSlot,
    User,
)
from grogu.repositories.conversation_repository import ConversationRepository
from grogu.repositories.memory_repository import MemoryRepository
from grogu.repositories.user_repository import UserRepository
from grogu.services.auth_service import AuthService
from grogu.services.chat_service import ChatService
from grogu.services.scheduling_service import SchedulingService

# ============================================================================
# Database Fixtures
# ============================================================================

@pytest.fixture
def mock_db():
    """Create a mock Motor async database."""
    db = AsyncMock()
    db.__getitem__ = MagicMock(side_effect=lambda key: AsyncMock())
    return db


@pytest.fixture
def mock_user_collection():
    """Create a mock MongoDB users collection."""
    collection = AsyncMock()
    return collection


@pytest.fixture
def mock_conversation_collection():
    """Create a mock MongoDB conversations collection."""
    collection = AsyncMock()
    return collection


@pytest.fixture
def mock_memory_collection():
    """Create a mock MongoDB memory collection."""
    collection = AsyncMock()
    return collection


# ============================================================================
# User Fixtures
# ============================================================================

@pytest.fixture
def fake_user() -> User:
    """Create a fake user entity for testing."""
    return User(
        id="user_123",
        email="test@example.com",
        name="Test User",
        hashed_password="$2b$12$abcdefghijklmnopqrstuvwxyz123456789",
        timezone="America/Los_Angeles",
        working_hours_start=9,
        working_hours_end=17,
        created_at=datetime.utcnow()
    )


@pytest.fixture
def fake_user_with_id() -> User:
    """Create a fake user with a specific ID."""
    user = User(
        id="507f1f77bcf86cd799439011",
        email="user@example.com",
        name="John Doe",
        hashed_password="hashed_password_here",
        timezone="America/New_York",
        working_hours_start=8,
        working_hours_end=18,
    )
    return user


# ============================================================================
# Mock Client Fixtures
# ============================================================================

@pytest.fixture
def mock_openai_client():
    """Create a mock AsyncOpenAI client."""
    client = AsyncMock()

    # Mock the chat.completions.create method
    completion_response = AsyncMock()
    message_mock = AsyncMock()
    message_mock.content = "Test response"
    message_mock.tool_calls = None
    completion_response.choices = [AsyncMock(message=message_mock)]

    client.chat.completions.create = AsyncMock(return_value=completion_response)

    return client


@pytest.fixture
def mock_calendar_client():
    """Create a mock calendar client."""
    client = AsyncMock()

    # Mock get_events to return empty list by default
    client.get_events = AsyncMock(return_value=[])

    # Mock create_event to return the created event
    async def create_event_side_effect(event: CalendarEvent) -> CalendarEvent:
        event.uid = "event_" + datetime.utcnow().isoformat()
        return event

    client.create_event = AsyncMock(side_effect=create_event_side_effect)

    return client


@pytest.fixture
def mock_reminders_client():
    """Create a mock reminders/Apple Reminders client."""
    client = AsyncMock()

    # Mock get_reminders to return empty list by default
    client.get_reminders = AsyncMock(return_value=[])

    # Mock create_reminder to return the created reminder
    async def create_reminder_side_effect(reminder: Reminder) -> Reminder:
        reminder.uid = "reminder_" + datetime.utcnow().isoformat()
        return reminder

    client.create_reminder = AsyncMock(side_effect=create_reminder_side_effect)

    return client


# ============================================================================
# Repository Fixtures
# ============================================================================

@pytest.fixture
def mock_user_repo(fake_user) -> UserRepository:
    """Create a mock user repository."""
    repo = AsyncMock(spec=UserRepository)

    # Mock create_user - return user with ID
    async def create_user_side_effect(user: User) -> User:
        user.id = str(uuid4())
        return user

    repo.create_user = AsyncMock(side_effect=create_user_side_effect)

    # Mock get_by_email
    repo.get_by_email = AsyncMock(return_value=None)

    # Mock get_by_id
    repo.get_by_id = AsyncMock(return_value=fake_user)

    # Mock update_preferences
    repo.update_preferences = AsyncMock(return_value=fake_user)

    return repo


@pytest.fixture
def mock_conversation_repo() -> ConversationRepository:
    """Create a mock conversation repository."""
    repo = AsyncMock(spec=ConversationRepository)

    # Mock create - returns conversation with ID
    async def create_side_effect(user_id: str):
        conv = Conversation(
            id=str(uuid4()),
            user_id=user_id,
            messages=[],
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        return conv

    repo.create = AsyncMock(side_effect=create_side_effect)

    # Mock get_by_id - returns conversation
    repo.get_by_id = AsyncMock(return_value=None)

    # Mock add_message - does not return anything
    repo.add_message = AsyncMock(return_value=None)

    # Mock get_messages - returns list of messages
    repo.get_messages = AsyncMock(return_value=[])

    # Mock list_by_user
    repo.list_by_user = AsyncMock(return_value=[])

    return repo


@pytest.fixture
def mock_memory_repo() -> MemoryRepository:
    """Create a mock memory repository."""
    repo = AsyncMock(spec=MemoryRepository)

    # Mock get - single value
    repo.get = AsyncMock(return_value=None)

    # Mock set - upsert
    repo.set = AsyncMock(return_value=None)

    # Mock delete
    repo.delete = AsyncMock(return_value=False)

    # Mock get_all_for_user
    async def get_all_for_user_side_effect(user_id: str):
        return {
            "timezone": "America/Los_Angeles",
            "working_hours_start": 9,
            "working_hours_end": 17,
            "name": "Test User"
        }

    repo.get_all_for_user = AsyncMock(side_effect=get_all_for_user_side_effect)

    return repo


# ============================================================================
# Tool Fixtures
# ============================================================================

class MockTool(BaseTool):
    """Simple mock tool for testing."""

    def __init__(self, name: str = "mock_tool", return_value: str = "mock result"):
        self._name = name
        self._return_value = return_value

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return "A mock tool for testing"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "param1": {
                    "type": "string",
                    "description": "Test parameter"
                }
            },
            "required": ["param1"]
        }

    async def execute(self, **kwargs: Any) -> str:
        return self._return_value


@pytest.fixture
def mock_tool_registry(mock_calendar_client, mock_reminders_client) -> ToolRegistry:
    """Create a pre-built ToolRegistry with mock tools."""
    from grogu.ai.tools import (
        CreateCalendarEventTool,
        CreateReminderTool,
        GetCalendarEventsTool,
        GetRemindersTool,
    )

    registry = ToolRegistry()

    # Register calendar tools
    registry.register(CreateCalendarEventTool(mock_calendar_client))
    registry.register(GetCalendarEventsTool(mock_calendar_client))

    # Register reminder tools
    registry.register(CreateReminderTool(mock_reminders_client))
    registry.register(GetRemindersTool(mock_reminders_client))

    return registry


@pytest.fixture
def mock_tool_registry_with_scheduling(
    mock_calendar_client,
    mock_reminders_client
) -> ToolRegistry:
    """Create a ToolRegistry with scheduling tool."""
    from grogu.ai.tools import (
        CreateCalendarEventTool,
        CreateReminderTool,
        GetCalendarEventsTool,
        GetRemindersTool,
        SuggestTimeSlotsTool,
    )

    scheduling_service = SchedulingService(mock_calendar_client)

    registry = ToolRegistry()

    # Register all tools
    registry.register(CreateCalendarEventTool(mock_calendar_client))
    registry.register(GetCalendarEventsTool(mock_calendar_client))
    registry.register(CreateReminderTool(mock_reminders_client))
    registry.register(GetRemindersTool(mock_reminders_client))
    registry.register(SuggestTimeSlotsTool(scheduling_service))

    return registry


# ============================================================================
# Service Fixtures
# ============================================================================

@pytest.fixture
def scheduling_service(mock_calendar_client) -> SchedulingService:
    """Create a real SchedulingService with mock calendar client."""
    return SchedulingService(mock_calendar_client)


@pytest.fixture
def auth_service(mock_user_repo) -> AuthService:
    """Create an AuthService with mocked user repository."""
    return AuthService(
        user_repo=mock_user_repo,
        secret_key="test_secret_key_12345",
        algorithm="HS256",
        expiration_minutes=1440,
    )


@pytest.fixture
def conversation_engine(
    mock_openai_client,
    mock_conversation_repo,
    mock_memory_repo,
) -> ConversationEngine:
    """Create a ConversationEngine with mocked dependencies."""
    registry = ToolRegistry()
    return ConversationEngine(
        openai_client=mock_openai_client,
        model="gpt-4",
        tool_registry=registry,
        conversation_repo=mock_conversation_repo,
        memory_repo=mock_memory_repo,
    )


@pytest.fixture
def chat_service(conversation_engine, mock_memory_repo) -> ChatService:
    """Create a ChatService with mocked dependencies."""
    return ChatService(engine=conversation_engine, memory_repo=mock_memory_repo)


# ============================================================================
# Common Test Data Fixtures
# ============================================================================

@pytest.fixture
def sample_calendar_event() -> CalendarEvent:
    """Create a sample calendar event."""
    start = datetime(2024, 2, 21, 10, 0)
    end = datetime(2024, 2, 21, 11, 0)
    return CalendarEvent(
        title="Team Meeting",
        start=start,
        end=end,
        description="Weekly team sync",
        location="Conference Room A",
        uid="event_001",
        calendar_name="Work"
    )


@pytest.fixture
def sample_reminder() -> Reminder:
    """Create a sample reminder."""
    return Reminder(
        title="Follow up on project",
        due_date=datetime(2024, 2, 25, 14, 0),
        completed=False,
        uid="reminder_001",
        list_name="Work"
    )


@pytest.fixture
def sample_time_slot() -> TimeSlot:
    """Create a sample time slot."""
    start = datetime(2024, 2, 21, 9, 0)
    end = datetime(2024, 2, 21, 10, 0)
    return TimeSlot(
        start=start,
        end=end,
        score=3.5
    )
