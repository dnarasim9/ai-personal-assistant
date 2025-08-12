"""Apple Reminders integration using CalDAV protocol."""

import asyncio
import logging
from typing import Optional

from icalendar import Calendar as ICalCalendar
from icalendar import Todo as ICalTodo

from grogu.core.exceptions import CalendarIntegrationError
from grogu.domain.entities import Reminder
from grogu.integrations.apple_calendar import _BaseCalDAVClient

logger = logging.getLogger(__name__)


class AppleRemindersClient(_BaseCalDAVClient):
    """CalDAV-based Apple Reminders integration client.

    Handles connection, authentication, and operations with Apple Reminders
    through the CalDAV protocol. All blocking CalDAV operations are wrapped
    in asyncio.to_thread() for non-blocking execution.
    """

    def __repr__(self) -> str:
        """Return string representation of client."""
        status = "connected" if self._principal else "disconnected"
        return f"AppleRemindersClient(username={self._username!r}, status={status})"

    async def get_reminders(
        self,
        list_name: Optional[str] = None,
        include_completed: bool = False,
    ) -> list[Reminder]:
        """Get reminders from specified list.

        Args:
            list_name: Specific reminder list to query. If None, searches all lists.
            include_completed: Whether to include completed reminders

        Returns:
            List of Reminder objects

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _get_reminders() -> list[Reminder]:
                reminders = []

                # Get reminder task lists (calendars)
                task_lists = self._principal.calendars()
                if list_name:
                    task_lists = [
                        tl
                        for tl in task_lists
                        if tl.name == list_name
                        or tl.get_properties().get("D:displayname") == list_name
                    ]

                for task_list in task_lists:
                    try:
                        # Get all todos from this list
                        todos = task_list.todos()

                        for todo in todos:
                            # Skip completed if not requested
                            if not include_completed and todo.get("status") == "COMPLETED":
                                continue

                            reminder = self._parse_reminder(todo)
                            if reminder:
                                reminders.append(reminder)
                    except Exception as list_error:
                        logger.warning("Error reading reminder list: %s", list_error)
                        continue

                return reminders

            reminders = await asyncio.to_thread(_get_reminders)
            logger.debug("Retrieved %d reminders", len(reminders))
            return reminders
        except Exception as e:
            logger.error("Failed to get reminders: %s", e)
            raise CalendarIntegrationError(f"Failed to get reminders: {e}") from e

    async def create_reminder(
        self,
        reminder: Reminder,
        list_name: Optional[str] = None,
    ) -> str:
        """Create a new reminder.

        Args:
            reminder: Reminder object to create
            list_name: Target reminder list. If None, uses default list.

        Returns:
            Reminder UID

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _create_reminder() -> str:
                # Get target task list
                task_lists = self._principal.calendars()
                target_list = None

                if list_name:
                    for tl in task_lists:
                        if (
                            tl.name == list_name
                            or tl.get_properties().get("D:displayname") == list_name
                        ):
                            target_list = tl
                            break
                else:
                    # Use first task list as default
                    target_list = task_lists[0] if task_lists else None

                if not target_list:
                    raise CalendarIntegrationError(
                        f"Reminder list '{list_name}' not found"
                    )

                # Create iCalendar todo wrapped in VCALENDAR
                ical_str = self._create_ical_todo(reminder)

                # Save reminder to list
                target_list.add_todo(ical_str)
                uid = str(reminder.uid or "")
                logger.info("Created reminder %s in list", uid)
                return uid

            uid = await asyncio.to_thread(_create_reminder)
            return uid
        except CalendarIntegrationError:
            raise
        except Exception as e:
            logger.error("Failed to create reminder: %s", e)
            raise CalendarIntegrationError(f"Failed to create reminder: {e}") from e

    async def complete_reminder(self, uid: str) -> bool:
        """Mark a reminder as completed.

        Args:
            uid: Reminder UID

        Returns:
            True if completion was successful, False otherwise

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _complete_reminder() -> bool:
                task_lists = self._principal.calendars()

                for task_list in task_lists:
                    try:
                        # Search for reminder with matching UID
                        todos = task_list.todos()
                        for todo in todos:
                            if str(todo.get("uid", "")) == uid:
                                # Mark as completed
                                todo["status"] = "COMPLETED"
                                todo.save()
                                logger.info("Completed reminder %s", uid)
                                return True
                    except Exception as list_error:
                        logger.debug("Error searching reminder list: %s", list_error)
                        continue

                logger.warning("Reminder %s not found", uid)
                return False

            success = await asyncio.to_thread(_complete_reminder)
            return success
        except Exception as e:
            logger.error("Failed to complete reminder: %s", e)
            raise CalendarIntegrationError(f"Failed to complete reminder: {e}") from e

    def _parse_reminder(self, caldav_todo) -> Optional[Reminder]:
        """Parse caldav todo to Reminder domain entity.

        Args:
            caldav_todo: caldav Todo wrapper object

        Returns:
            Reminder object or None if parsing fails
        """
        try:
            # caldav returns Todo wrappers; extract the icalendar component
            ical_todo = (
                caldav_todo.icalendar_component
                if hasattr(caldav_todo, "icalendar_component")
                else caldav_todo.data
            )

            uid = str(ical_todo.get("uid", ""))
            title = str(ical_todo.get("summary", "Untitled"))
            description = str(ical_todo.get("description", ""))
            due_date = ical_todo.get("due")
            priority = ical_todo.get("priority")
            completed = ical_todo.get("status") == "COMPLETED"

            # Handle both datetime and date objects
            if due_date:
                due_date = due_date.dt if hasattr(due_date, "dt") else due_date

            # Parse priority (0-9 scale, convert to 1-5)
            priority_level = 3  # default medium
            if priority:
                try:
                    p = int(priority)
                    if p in (1, 2):
                        priority_level = 5  # high
                    elif p in (3, 4, 5):
                        priority_level = 3  # medium
                    elif p in (6, 7, 8, 9):
                        priority_level = 1  # low
                except (ValueError, TypeError):
                    pass

            return Reminder(
                uid=uid,
                title=title,
                description=description,
                due_date=due_date,
                priority=priority_level,
                completed=completed,
            )
        except Exception as e:
            logger.debug("Failed to parse reminder: %s", e)
            return None

    def _create_ical_todo(self, reminder: Reminder) -> str:
        """Create iCalendar todo string from Reminder domain entity.

        Args:
            reminder: Reminder object

        Returns:
            iCalendar string with VCALENDAR wrapper
        """
        cal = ICalCalendar()
        cal.add("prodid", "-//Grogu//Reminders//EN")
        cal.add("version", "2.0")

        ical_todo = ICalTodo()
        ical_todo.add("summary", reminder.title)

        if reminder.uid:
            ical_todo.add("uid", reminder.uid)
        else:
            import uuid

            ical_todo.add("uid", str(uuid.uuid4()))

        if reminder.description:
            ical_todo.add("description", reminder.description)
        if reminder.due_date:
            ical_todo.add("due", reminder.due_date)
        if reminder.completed:
            ical_todo.add("status", "COMPLETED")

        # Convert priority (1-5 scale) to iCalendar priority (0-9)
        if reminder.priority:
            if reminder.priority >= 4:
                ical_priority = 1  # high
            elif reminder.priority >= 2:
                ical_priority = 5  # medium
            else:
                ical_priority = 9  # low
            ical_todo.add("priority", ical_priority)

        cal.add_component(ical_todo)
        return cal.to_ical().decode("utf-8")
