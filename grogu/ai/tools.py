import logging
from typing import Any

from dateutil import parser as dateutil_parser

from grogu.ai.tool_registry import BaseTool
from grogu.domain.entities import CalendarEvent, Reminder
from grogu.integrations.protocols import CalendarClient, RemindersClient
from grogu.services.scheduling_service import SchedulingService

logger = logging.getLogger(__name__)


class CreateCalendarEventTool(BaseTool):
    """Tool for creating calendar events."""

    def __init__(self, calendar_client: CalendarClient):
        """
        Initialize the calendar event creation tool.

        Args:
            calendar_client: Client for interacting with calendar service.
        """
        self.calendar_client = calendar_client

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(calendar_client={self.calendar_client!r})"

    @property
    def name(self) -> str:
        return "create_calendar_event"

    @property
    def description(self) -> str:
        return "Create a new event in the calendar with title, start time, end time, optional description and location"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Event title"
                },
                "start": {
                    "type": "string",
                    "description": "Event start time (ISO format or natural language)"
                },
                "end": {
                    "type": "string",
                    "description": "Event end time (ISO format or natural language)"
                },
                "description": {
                    "type": "string",
                    "description": "Optional event description"
                },
                "location": {
                    "type": "string",
                    "description": "Optional event location"
                }
            },
            "required": ["title", "start", "end"]
        }

    async def execute(self, **kwargs: Any) -> str:
        """Execute calendar event creation."""
        title = kwargs.get("title")
        start_str = kwargs.get("start")
        end_str = kwargs.get("end")
        description = kwargs.get("description", "")
        location = kwargs.get("location", "")

        # Parse datetime strings
        try:
            start_time = dateutil_parser.parse(start_str)
            end_time = dateutil_parser.parse(end_str)
        except (ValueError, TypeError) as e:
            logger.error("Failed to parse datetime: %s", str(e))
            return "Error: Could not parse the provided date/time values. Please use ISO format or natural language like '2024-01-15 3pm'"

        # Create calendar event
        event = CalendarEvent(
            title=title,
            start=start_time,
            end=end_time,
            description=description,
            location=location
        )

        # Call calendar client to create event
        await self.calendar_client.create_event(event)

        return f"Calendar event '{title}' created successfully from {start_time} to {end_time}"


class GetCalendarEventsTool(BaseTool):
    """Tool for retrieving calendar events."""

    def __init__(self, calendar_client: CalendarClient):
        """
        Initialize the calendar events retrieval tool.

        Args:
            calendar_client: Client for interacting with calendar service.
        """
        self.calendar_client = calendar_client

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(calendar_client={self.calendar_client!r})"

    @property
    def name(self) -> str:
        return "get_calendar_events"

    @property
    def description(self) -> str:
        return "Get calendar events within a date range"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "start_date": {
                    "type": "string",
                    "description": "Start date (ISO format or natural language)"
                },
                "end_date": {
                    "type": "string",
                    "description": "End date (ISO format or natural language)"
                }
            },
            "required": ["start_date", "end_date"]
        }

    async def execute(self, **kwargs: Any) -> str:
        """Execute calendar events retrieval."""
        start_date_str = kwargs.get("start_date")
        end_date_str = kwargs.get("end_date")

        # Parse datetime strings
        try:
            start_date = dateutil_parser.parse(start_date_str)
            end_date = dateutil_parser.parse(end_date_str)
        except (ValueError, TypeError) as e:
            logger.error("Failed to parse datetime: %s", str(e))
            return "Error: Could not parse the provided date/time values. Please use ISO format or natural language like '2024-01-15'"

        # Fetch events from calendar client
        events = await self.calendar_client.get_events(start_date, end_date)

        if not events:
            return f"No calendar events found between {start_date.date()} and {end_date.date()}"

        # Format events for display
        event_list = []
        for event in events:
            event_str = f"- {event.title} ({event.start} to {event.end})"
            if event.location:
                event_str += f" at {event.location}"
            event_list.append(event_str)

        result = f"Found {len(events)} event(s):\n" + "\n".join(event_list)
        return result


class CreateReminderTool(BaseTool):
    """Tool for creating reminders."""

    def __init__(self, reminders_client: RemindersClient):
        """
        Initialize the reminder creation tool.

        Args:
            reminders_client: Client for interacting with reminders service.
        """
        self.reminders_client = reminders_client

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(reminders_client={self.reminders_client!r})"

    @property
    def name(self) -> str:
        return "create_reminder"

    @property
    def description(self) -> str:
        return "Create a new reminder with title and optional due date"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Reminder title"
                },
                "due_date": {
                    "type": "string",
                    "description": "Optional due date (ISO format or natural language)"
                }
            },
            "required": ["title"]
        }

    async def execute(self, **kwargs: Any) -> str:
        """Execute reminder creation."""
        title = kwargs.get("title")
        due_date_str = kwargs.get("due_date")

        # Parse due date if provided
        due_date = None
        if due_date_str:
            try:
                due_date = dateutil_parser.parse(due_date_str)
            except (ValueError, TypeError) as e:
                logger.error("Failed to parse due date: %s", str(e))
                return "Error: Could not parse the provided due date. Please use ISO format or natural language like '2024-01-15'"

        # Create reminder
        reminder = Reminder(
            title=title,
            due_date=due_date,
            completed=False
        )

        # Call reminders client to create reminder
        await self.reminders_client.create_reminder(reminder)

        if due_date:
            return f"Reminder '{title}' created with due date {due_date.date()}"
        else:
            return f"Reminder '{title}' created"


class GetRemindersTool(BaseTool):
    """Tool for retrieving reminders."""

    def __init__(self, reminders_client: RemindersClient):
        """
        Initialize the reminders retrieval tool.

        Args:
            reminders_client: Client for interacting with reminders service.
        """
        self.reminders_client = reminders_client

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(reminders_client={self.reminders_client!r})"

    @property
    def name(self) -> str:
        return "get_reminders"

    @property
    def description(self) -> str:
        return "Get reminders, optionally filtering completed ones"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "include_completed": {
                    "type": "boolean",
                    "description": "Whether to include completed reminders (default: false)"
                }
            }
        }

    async def execute(self, **kwargs: Any) -> str:
        """Execute reminders retrieval."""
        include_completed = kwargs.get("include_completed", False)

        # Fetch reminders from client
        reminders = await self.reminders_client.get_reminders(include_completed=include_completed)

        if not reminders:
            return "No reminders found"

        # Format reminders for display
        reminder_list = []
        for reminder in reminders:
            status = "✓" if reminder.completed else "○"
            reminder_str = f"{status} {reminder.title}"
            if reminder.due_date:
                reminder_str += f" (due {reminder.due_date.date()})"
            reminder_list.append(reminder_str)

        result = f"Found {len(reminders)} reminder(s):\n" + "\n".join(reminder_list)
        return result


class SuggestTimeSlotsTool(BaseTool):
    """Tool for suggesting available time slots for activities."""

    def __init__(self, scheduling_service: SchedulingService):
        """
        Initialize the time slots suggestion tool.

        Args:
            scheduling_service: Service for finding available time slots.
        """
        self.scheduling_service = scheduling_service

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(scheduling_service={self.scheduling_service!r})"

    @property
    def name(self) -> str:
        return "suggest_time_slots"

    @property
    def description(self) -> str:
        return "Suggest available time slots for an activity within a date range"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "activity_name": {
                    "type": "string",
                    "description": "Name of the activity to schedule"
                },
                "duration_minutes": {
                    "type": "integer",
                    "description": "Duration of the activity in minutes"
                },
                "date_range_start": {
                    "type": "string",
                    "description": "Start of date range (ISO format or natural language)"
                },
                "date_range_end": {
                    "type": "string",
                    "description": "End of date range (ISO format or natural language)"
                },
                "working_hours_start": {
                    "type": "integer",
                    "description": "Start of working hours (24-hour format, default: 9)"
                },
                "working_hours_end": {
                    "type": "integer",
                    "description": "End of working hours (24-hour format, default: 17)"
                },
                "timezone": {
                    "type": "string",
                    "description": "Timezone (default: America/Los_Angeles)"
                }
            },
            "required": ["activity_name", "duration_minutes", "date_range_start", "date_range_end"]
        }

    async def execute(self, **kwargs: Any) -> str:
        """Execute time slots suggestion."""
        activity_name = kwargs.get("activity_name")
        duration_minutes = kwargs.get("duration_minutes")
        start_date_str = kwargs.get("date_range_start")
        end_date_str = kwargs.get("date_range_end")
        working_hours_start = kwargs.get("working_hours_start", 9)
        working_hours_end = kwargs.get("working_hours_end", 17)
        timezone = kwargs.get("timezone", "America/Los_Angeles")

        # Parse date range
        try:
            start_date = dateutil_parser.parse(start_date_str)
            end_date = dateutil_parser.parse(end_date_str)
        except (ValueError, TypeError) as e:
            logger.error("Failed to parse datetime: %s", str(e))
            return "Error: Could not parse the provided date/time values. Please use ISO format or natural language like '2024-01-15'"

        # Find available slots
        available_slots = await self.scheduling_service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=working_hours_start,
            working_hours_end=working_hours_end,
            timezone=timezone
        )

        if not available_slots:
            return f"No available time slots found for '{activity_name}' ({duration_minutes} min) between {start_date.date()} and {end_date.date()}"

        # Format slots for display
        slot_list = []
        for slot in available_slots:
            slot_str = f"- {slot.start.strftime('%a %b %d, %I:%M %p')} to {slot.end.strftime('%I:%M %p')}"
            slot_list.append(slot_str)

        result = f"Found {len(available_slots)} available slot(s) for '{activity_name}':\n" + "\n".join(slot_list)
        return result
