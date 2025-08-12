"""Apple Calendar integration using CalDAV protocol."""

import asyncio
import logging
from datetime import datetime
from typing import Optional

from caldav import DAVClient
from icalendar import Calendar as ICalCalendar
from icalendar import Event as ICalEvent

from grogu.core.exceptions import CalendarIntegrationError
from grogu.domain.entities import CalendarEvent

logger = logging.getLogger(__name__)


class _BaseCalDAVClient:
    """Base class for shared CalDAV connection logic.

    Provides common initialization and connection management for both
    Calendar and Reminders clients.
    """

    def __init__(self, url: str, username: str, password: str) -> None:
        """Initialize CalDAV client base.

        Args:
            url: CalDAV server URL (e.g., https://caldav.icloud.com/)
            username: CalDAV username/email
            password: CalDAV password or app-specific password
        """
        self._url = url
        self._username = username
        self._password = password
        self._client: Optional[DAVClient] = None
        self._principal = None

    async def connect(self) -> None:
        """Establish CalDAV connection.

        Raises:
            CalendarIntegrationError: If connection fails
        """
        try:

            def _connect() -> DAVClient:
                client = DAVClient(
                    url=self._url,
                    username=self._username,
                    password=self._password,
                )
                # Test connection by getting principal
                client.principal()  # Test connection
                logger.debug("Connected to CalDAV server for %s", self._username)
                return client

            self._client = await asyncio.to_thread(_connect)
            self._principal = await asyncio.to_thread(self._client.principal)
            logger.info("Successfully connected to CalDAV for %s", self._username)
        except Exception as e:
            logger.error("Failed to connect to CalDAV: %s", e)
            raise CalendarIntegrationError(f"Connection failed: {e}") from e

    def _ensure_connected(self) -> None:
        """Verify that the client is connected.

        Raises:
            CalendarIntegrationError: If not connected
        """
        if not self._principal:
            raise CalendarIntegrationError("Not connected. Call connect() first.")


class AppleCalendarClient(_BaseCalDAVClient):
    """CalDAV-based Apple Calendar integration client.

    Handles connection, authentication, and operations with Apple Calendar
    through the CalDAV protocol. All blocking CalDAV operations are wrapped
    in asyncio.to_thread() for non-blocking execution.
    """

    def __repr__(self) -> str:
        """Return string representation of client."""
        status = "connected" if self._principal else "disconnected"
        return f"AppleCalendarClient(username={self._username!r}, status={status})"

    async def get_calendars(self) -> list[str]:
        """Get list of available calendars.

        Returns:
            List of calendar names/identifiers

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _get_calendars() -> list[str]:
                calendars = self._principal.calendars()
                return [
                    cal.name or cal.get_properties()["D:displayname"]
                    for cal in calendars
                ]

            calendar_names = await asyncio.to_thread(_get_calendars)
            logger.debug("Retrieved %d calendars", len(calendar_names))
            return calendar_names
        except Exception as e:
            logger.error("Failed to get calendars: %s", e)
            raise CalendarIntegrationError(f"Failed to get calendars: {e}") from e

    async def get_events(
        self,
        start: datetime,
        end: datetime,
        calendar_name: Optional[str] = None,
    ) -> list[CalendarEvent]:
        """Get events within date range.

        Args:
            start: Start date/datetime
            end: End date/datetime
            calendar_name: Specific calendar to query. If None, searches all calendars.

        Returns:
            List of CalendarEvent objects

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _get_events() -> list[CalendarEvent]:
                events = []

                # Get calendars to search
                calendars = self._principal.calendars()
                if calendar_name:
                    calendars = [
                        c
                        for c in calendars
                        if c.name == calendar_name
                        or c.get_properties().get("D:displayname") == calendar_name
                    ]

                for calendar in calendars:
                    try:
                        # Search for events in date range
                        ical_events = calendar.search(
                            start=start,
                            end=end,
                            expand=True,
                        )

                        for ical_event in ical_events:
                            event = self._parse_event(ical_event)
                            if event:
                                events.append(event)
                    except Exception as cal_error:
                        logger.warning("Error searching calendar: %s", cal_error)
                        continue

                return events

            events = await asyncio.to_thread(_get_events)
            logger.debug("Retrieved %d events", len(events))
            return events
        except Exception as e:
            logger.error("Failed to get events: %s", e)
            raise CalendarIntegrationError(f"Failed to get events: {e}") from e

    async def create_event(
        self,
        event: CalendarEvent,
        calendar_name: Optional[str] = None,
    ) -> str:
        """Create a new event.

        Args:
            event: CalendarEvent object to create
            calendar_name: Target calendar. If None, uses default calendar.

        Returns:
            Event UID

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _create_event() -> str:
                # Get target calendar
                calendars = self._principal.calendars()
                target_calendar = None

                if calendar_name:
                    for cal in calendars:
                        if (
                            cal.name == calendar_name
                            or cal.get_properties().get("D:displayname")
                            == calendar_name
                        ):
                            target_calendar = cal
                            break
                else:
                    # Use first calendar as default
                    target_calendar = calendars[0] if calendars else None

                if not target_calendar:
                    raise CalendarIntegrationError(
                        f"Calendar '{calendar_name}' not found"
                    )

                # Create iCalendar event wrapped in VCALENDAR
                ical_str = self._create_ical_event(event)

                # Save event to calendar
                target_calendar.add_event(ical_str)
                uid = str(event.uid or "")
                logger.info("Created event %s in calendar", uid)
                return uid

            uid = await asyncio.to_thread(_create_event)
            return uid
        except CalendarIntegrationError:
            raise
        except Exception as e:
            logger.error("Failed to create event: %s", e)
            raise CalendarIntegrationError(f"Failed to create event: {e}") from e

    async def delete_event(self, uid: str) -> bool:
        """Delete an event by UID.

        Args:
            uid: Event UID

        Returns:
            True if deletion was successful, False otherwise

        Raises:
            CalendarIntegrationError: If operation fails
        """
        self._ensure_connected()

        try:

            def _delete_event() -> bool:
                calendars = self._principal.calendars()

                for calendar in calendars:
                    try:
                        # Search for event with matching UID
                        events = calendar.search(uid=uid)
                        if events:
                            event = events[0]
                            event.delete()
                            logger.info("Deleted event %s", uid)
                            return True
                    except Exception as cal_error:
                        logger.debug("Error searching calendar for UID: %s", cal_error)
                        continue

                logger.warning("Event %s not found", uid)
                return False

            success = await asyncio.to_thread(_delete_event)
            return success
        except Exception as e:
            logger.error("Failed to delete event: %s", e)
            raise CalendarIntegrationError(f"Failed to delete event: {e}") from e

    def _parse_event(self, caldav_event) -> Optional[CalendarEvent]:
        """Parse caldav event to CalendarEvent domain entity.

        Args:
            caldav_event: caldav Event wrapper object

        Returns:
            CalendarEvent object or None if parsing fails
        """
        try:
            # caldav returns Event wrappers; extract the icalendar component
            ical_event = (
                caldav_event.icalendar_component
                if hasattr(caldav_event, "icalendar_component")
                else caldav_event.data
            )

            uid = str(ical_event.get("uid", ""))
            title = str(ical_event.get("summary", "Untitled"))
            description = str(ical_event.get("description", ""))
            start = ical_event.get("dtstart")
            end = ical_event.get("dtend")
            location = str(ical_event.get("location", ""))

            # Handle both datetime and date objects
            if start:
                start = start.dt if hasattr(start, "dt") else start
            if end:
                end = end.dt if hasattr(end, "dt") else end

            return CalendarEvent(
                uid=uid,
                title=title,
                description=description,
                start=start,
                end=end,
                location=location,
            )
        except Exception as e:
            logger.debug("Failed to parse event: %s", e)
            return None

    def _create_ical_event(self, event: CalendarEvent) -> str:
        """Create iCalendar event string from CalendarEvent domain entity.

        Args:
            event: CalendarEvent object

        Returns:
            iCalendar string with VCALENDAR wrapper
        """
        cal = ICalCalendar()
        cal.add("prodid", "-//Grogu//Calendar//EN")
        cal.add("version", "2.0")

        ical_event = ICalEvent()
        ical_event.add("summary", event.title)

        if event.uid:
            ical_event.add("uid", event.uid)
        else:
            import uuid

            ical_event.add("uid", str(uuid.uuid4()))

        if event.description:
            ical_event.add("description", event.description)
        if event.start:
            ical_event.add("dtstart", event.start)
        if event.end:
            ical_event.add("dtend", event.end)
        if event.location:
            ical_event.add("location", event.location)

        cal.add_component(ical_event)
        return cal.to_ical().decode("utf-8")
