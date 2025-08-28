"""Unit tests for individual tool implementations."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from grogu.ai.tools import (
    CreateCalendarEventTool,
    CreateReminderTool,
    GetCalendarEventsTool,
    GetRemindersTool,
    SuggestTimeSlotsTool,
)
from grogu.domain.entities import CalendarEvent, Reminder, TimeSlot


class TestCreateCalendarEventTool:
    """Test suite for CreateCalendarEventTool."""

    @pytest.mark.asyncio
    async def test_create_event_tool_execute(self):
        """Test creating a calendar event through the tool."""
        # Arrange
        mock_calendar = AsyncMock()
        event_mock = CalendarEvent(
            title="Test Event",
            start=datetime(2024, 2, 21, 10, 0),
            end=datetime(2024, 2, 21, 11, 0),
            uid="event_123"
        )
        mock_calendar.create_event = AsyncMock(return_value=event_mock)

        tool = CreateCalendarEventTool(mock_calendar)

        # Act
        result = await tool.execute(
            title="Test Event",
            start="2024-02-21T10:00:00",
            end="2024-02-21T11:00:00",
            description="Test description",
            location="Room 101"
        )

        # Assert
        assert "Test Event" in result
        assert "created successfully" in result
        mock_calendar.create_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_event_tool_name(self):
        """Test tool name property."""
        # Arrange
        mock_calendar = AsyncMock()
        tool = CreateCalendarEventTool(mock_calendar)

        # Act
        name = tool.name

        # Assert
        assert name == "create_calendar_event"

    @pytest.mark.asyncio
    async def test_create_event_tool_description(self):
        """Test tool description property."""
        # Arrange
        mock_calendar = AsyncMock()
        tool = CreateCalendarEventTool(mock_calendar)

        # Act
        description = tool.description

        # Assert
        assert "Create" in description
        assert "calendar" in description.lower()

    @pytest.mark.asyncio
    async def test_create_event_tool_parameters_schema(self):
        """Test tool parameters schema."""
        # Arrange
        mock_calendar = AsyncMock()
        tool = CreateCalendarEventTool(mock_calendar)

        # Act
        schema = tool.parameters_schema

        # Assert
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "title" in schema["properties"]
        assert "start" in schema["properties"]
        assert "end" in schema["properties"]
        assert "description" in schema["properties"]
        assert "location" in schema["properties"]
        assert "required" in schema
        assert "title" in schema["required"]
        assert "start" in schema["required"]
        assert "end" in schema["required"]


class TestGetCalendarEventsTool:
    """Test suite for GetCalendarEventsTool."""

    @pytest.mark.asyncio
    async def test_get_events_tool_execute_with_events(self):
        """Test retrieving calendar events through the tool."""
        # Arrange
        mock_calendar = AsyncMock()
        events = [
            CalendarEvent(
                title="Meeting 1",
                start=datetime(2024, 2, 21, 10, 0),
                end=datetime(2024, 2, 21, 11, 0),
                location="Room A"
            ),
            CalendarEvent(
                title="Meeting 2",
                start=datetime(2024, 2, 21, 14, 0),
                end=datetime(2024, 2, 21, 15, 0),
                location="Room B"
            ),
        ]
        mock_calendar.get_events = AsyncMock(return_value=events)

        tool = GetCalendarEventsTool(mock_calendar)

        # Act
        result = await tool.execute(
            start_date="2024-02-21T09:00:00",
            end_date="2024-02-21T17:00:00"
        )

        # Assert
        assert "Found 2 event(s)" in result
        assert "Meeting 1" in result
        assert "Meeting 2" in result
        assert "Room A" in result
        assert "Room B" in result

    @pytest.mark.asyncio
    async def test_get_events_tool_execute_no_events(self):
        """Test retrieving when no events exist."""
        # Arrange
        mock_calendar = AsyncMock()
        mock_calendar.get_events = AsyncMock(return_value=[])

        tool = GetCalendarEventsTool(mock_calendar)

        # Act
        result = await tool.execute(
            start_date="2024-02-21T09:00:00",
            end_date="2024-02-21T17:00:00"
        )

        # Assert
        assert "No calendar events found" in result

    @pytest.mark.asyncio
    async def test_get_events_tool_name(self):
        """Test tool name property."""
        # Arrange
        mock_calendar = AsyncMock()
        tool = GetCalendarEventsTool(mock_calendar)

        # Act
        name = tool.name

        # Assert
        assert name == "get_calendar_events"


class TestCreateReminderTool:
    """Test suite for CreateReminderTool."""

    @pytest.mark.asyncio
    async def test_create_reminder_tool_execute(self):
        """Test creating a reminder through the tool."""
        # Arrange
        mock_reminders = AsyncMock()
        reminder_mock = Reminder(
            title="Test Reminder",
            due_date=datetime(2024, 2, 25, 14, 0),
            uid="reminder_123"
        )
        mock_reminders.create_reminder = AsyncMock(return_value=reminder_mock)

        tool = CreateReminderTool(mock_reminders)

        # Act
        result = await tool.execute(
            title="Test Reminder",
            due_date="2024-02-25T14:00:00"
        )

        # Assert
        assert "Test Reminder" in result
        assert "created" in result
        assert "2024-02-25" in result
        mock_reminders.create_reminder.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_reminder_tool_without_due_date(self):
        """Test creating a reminder without due date."""
        # Arrange
        mock_reminders = AsyncMock()
        reminder_mock = Reminder(
            title="Quick Task",
            due_date=None,
            uid="reminder_456"
        )
        mock_reminders.create_reminder = AsyncMock(return_value=reminder_mock)

        tool = CreateReminderTool(mock_reminders)

        # Act
        result = await tool.execute(title="Quick Task")

        # Assert
        assert "Quick Task" in result
        assert "created" in result

    @pytest.mark.asyncio
    async def test_create_reminder_tool_name(self):
        """Test tool name property."""
        # Arrange
        mock_reminders = AsyncMock()
        tool = CreateReminderTool(mock_reminders)

        # Act
        name = tool.name

        # Assert
        assert name == "create_reminder"


class TestGetRemindersTool:
    """Test suite for GetRemindersTool."""

    @pytest.mark.asyncio
    async def test_get_reminders_tool_execute_with_reminders(self):
        """Test retrieving reminders through the tool."""
        # Arrange
        mock_reminders = AsyncMock()
        reminders = [
            Reminder(
                title="Task 1",
                due_date=datetime(2024, 2, 25),
                completed=False
            ),
            Reminder(
                title="Task 2",
                due_date=datetime(2024, 2, 26),
                completed=True
            ),
        ]
        mock_reminders.get_reminders = AsyncMock(return_value=reminders)

        tool = GetRemindersTool(mock_reminders)

        # Act
        result = await tool.execute(include_completed=True)

        # Assert
        assert "Found 2 reminder(s)" in result
        assert "Task 1" in result
        assert "Task 2" in result

    @pytest.mark.asyncio
    async def test_get_reminders_tool_execute_no_reminders(self):
        """Test retrieving when no reminders exist."""
        # Arrange
        mock_reminders = AsyncMock()
        mock_reminders.get_reminders = AsyncMock(return_value=[])

        tool = GetRemindersTool(mock_reminders)

        # Act
        result = await tool.execute()

        # Assert
        assert "No reminders found" in result

    @pytest.mark.asyncio
    async def test_get_reminders_tool_name(self):
        """Test tool name property."""
        # Arrange
        mock_reminders = AsyncMock()
        tool = GetRemindersTool(mock_reminders)

        # Act
        name = tool.name

        # Assert
        assert name == "get_reminders"


class TestSuggestTimeSlotsTool:
    """Test suite for SuggestTimeSlotsTool."""

    @pytest.mark.asyncio
    async def test_suggest_slots_tool_execute_with_slots(self):
        """Test suggesting time slots through the tool."""
        # Arrange
        mock_scheduling = AsyncMock()
        slots = [
            TimeSlot(
                start=datetime(2024, 2, 21, 9, 0),
                end=datetime(2024, 2, 21, 10, 0),
                score=3.5
            ),
            TimeSlot(
                start=datetime(2024, 2, 21, 10, 30),
                end=datetime(2024, 2, 21, 11, 30),
                score=3.2
            ),
        ]
        mock_scheduling.find_available_slots = AsyncMock(return_value=slots)

        tool = SuggestTimeSlotsTool(mock_scheduling)

        # Act
        result = await tool.execute(
            activity_name="Team Meeting",
            duration_minutes=60,
            date_range_start="2024-02-21T09:00:00",
            date_range_end="2024-02-21T17:00:00",
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        assert "Found 2 available slot(s)" in result
        assert "Team Meeting" in result
        mock_scheduling.find_available_slots.assert_called_once()

    @pytest.mark.asyncio
    async def test_suggest_slots_tool_execute_no_slots(self):
        """Test suggesting slots when none are available."""
        # Arrange
        mock_scheduling = AsyncMock()
        mock_scheduling.find_available_slots = AsyncMock(return_value=[])

        tool = SuggestTimeSlotsTool(mock_scheduling)

        # Act
        result = await tool.execute(
            activity_name="Meeting",
            duration_minutes=60,
            date_range_start="2024-02-21T09:00:00",
            date_range_end="2024-02-21T17:00:00"
        )

        # Assert
        assert "No available time slots found" in result
        assert "Meeting" in result

    @pytest.mark.asyncio
    async def test_suggest_slots_tool_name(self):
        """Test tool name property."""
        # Arrange
        mock_scheduling = AsyncMock()
        tool = SuggestTimeSlotsTool(mock_scheduling)

        # Act
        name = tool.name

        # Assert
        assert name == "suggest_time_slots"

    @pytest.mark.asyncio
    async def test_suggest_slots_tool_parameters_schema(self):
        """Test tool parameters schema."""
        # Arrange
        mock_scheduling = AsyncMock()
        tool = SuggestTimeSlotsTool(mock_scheduling)

        # Act
        schema = tool.parameters_schema

        # Assert
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "activity_name" in schema["properties"]
        assert "duration_minutes" in schema["properties"]
        assert "date_range_start" in schema["properties"]
        assert "date_range_end" in schema["properties"]
        assert "working_hours_start" in schema["properties"]
        assert "working_hours_end" in schema["properties"]
        assert "timezone" in schema["properties"]

        required = schema["required"]
        assert "activity_name" in required
        assert "duration_minutes" in required
        assert "date_range_start" in required
        assert "date_range_end" in required

    @pytest.mark.asyncio
    async def test_suggest_slots_tool_with_defaults(self):
        """Test that tool uses default values for optional parameters."""
        # Arrange
        mock_scheduling = AsyncMock()
        slots = [
            TimeSlot(
                start=datetime(2024, 2, 21, 9, 0),
                end=datetime(2024, 2, 21, 10, 0),
                score=3.5
            ),
        ]
        mock_scheduling.find_available_slots = AsyncMock(return_value=slots)

        tool = SuggestTimeSlotsTool(mock_scheduling)

        # Act
        result = await tool.execute(
            activity_name="Quick Chat",
            duration_minutes=30,
            date_range_start="2024-02-21",
            date_range_end="2024-02-22"
            # No working_hours_start/end/timezone provided - should use defaults
        )

        # Assert
        assert "Quick Chat" in result
        # Verify the service was called with defaults
        mock_scheduling.find_available_slots.assert_called_once()
        call_kwargs = mock_scheduling.find_available_slots.call_args.kwargs
        assert call_kwargs.get("working_hours_start") == 9
        assert call_kwargs.get("working_hours_end") == 17
        assert call_kwargs.get("timezone") == "America/Los_Angeles"
