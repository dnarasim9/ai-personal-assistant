import logging
from datetime import datetime, timedelta
from typing import Any

import pytz

from grogu.domain.entities import TimeSlot
from grogu.integrations.protocols import CalendarClient

logger = logging.getLogger(__name__)


class SchedulingService:
    """Service for finding available time slots for scheduling activities."""

    def __init__(self, calendar_client: CalendarClient):
        """
        Initialize the scheduling service.

        Args:
            calendar_client: Client for retrieving calendar events.
        """
        self.calendar_client = calendar_client

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(calendar_client={self.calendar_client!r})"

    async def find_available_slots(
        self,
        start_date: datetime,
        end_date: datetime,
        duration_minutes: int,
        working_hours_start: int = 9,
        working_hours_end: int = 17,
        timezone: str = "America/Los_Angeles"
    ) -> list[TimeSlot]:
        """
        Find available time slots within a date range.

        This algorithm:
        1. Fetches existing events for the date range
        2. Generates candidate slots within working hours for each day
        3. Filters out slots that overlap with existing events
        4. Scores remaining slots (morning preference, buffer time around them)
        5. Returns top slots sorted by score (max 5)

        Args:
            start_date: Start of the search date range.
            end_date: End of the search date range.
            duration_minutes: Required duration for the activity in minutes.
            working_hours_start: Start hour of working hours (default: 9).
            working_hours_end: End hour of working hours (default: 17).
            timezone: Timezone for scheduling (default: America/Los_Angeles).

        Returns:
            List of up to 5 available TimeSlot objects, sorted by score (best first).
        """
        # Get timezone object
        tz = pytz.timezone(timezone)

        # Ensure dates are timezone-aware
        if start_date.tzinfo is None:
            start_date = tz.localize(start_date)
        else:
            start_date = start_date.astimezone(tz)

        if end_date.tzinfo is None:
            end_date = tz.localize(end_date)
        else:
            end_date = end_date.astimezone(tz)

        # Step 1: Fetch existing events
        existing_events = await self.calendar_client.get_events(start_date, end_date)

        # Step 2: Generate candidate slots
        candidate_slots = self._generate_candidate_slots(
            start_date,
            end_date,
            duration_minutes,
            working_hours_start,
            working_hours_end,
            tz
        )

        # Step 3: Filter out slots that overlap with existing events
        available_slots = self._filter_overlapping_slots(candidate_slots, existing_events)

        # Step 4: Score remaining slots
        scored_slots = self._score_slots(available_slots, existing_events, working_hours_start)

        # Step 5: Return top 5 slots sorted by score
        return sorted(scored_slots, key=lambda s: s.score, reverse=True)[:5]

    def _generate_candidate_slots(
        self,
        start_date: datetime,
        end_date: datetime,
        duration_minutes: int,
        working_hours_start: int,
        working_hours_end: int,
        tz: Any
    ) -> list[TimeSlot]:
        """Generate all possible slots within working hours for the date range."""
        slots = []
        current_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

        while current_date.date() <= end_date.date():
            # Generate 30-minute interval slots throughout working hours
            for hour in range(working_hours_start, working_hours_end):
                for minute in [0, 30]:
                    slot_start = current_date.replace(hour=hour, minute=minute)
                    slot_end = slot_start + timedelta(minutes=duration_minutes)

                    # Check if slot fits within working hours
                    if slot_end.hour < working_hours_end or (
                        slot_end.hour == working_hours_end and slot_end.minute == 0
                    ):
                        # Make sure slot is not before start_date or after end_date
                        if slot_start >= start_date and slot_end <= end_date:
                            slots.append(TimeSlot(start=slot_start, end=slot_end))

            # Move to next day
            current_date += timedelta(days=1)

        logger.info("Generated %d candidate slots", len(slots))
        return slots

    def _filter_overlapping_slots(
        self,
        candidate_slots: list[TimeSlot],
        existing_events: list
    ) -> list[TimeSlot]:
        """Filter out slots that overlap with existing calendar events."""
        available_slots = []

        for slot in candidate_slots:
            slot_start = slot.start
            slot_end = slot.end
            has_conflict = False

            for event in existing_events:
                # Check if slot overlaps with event
                if (slot_start < event.end and slot_end > event.start):
                    has_conflict = True
                    break

            if not has_conflict:
                available_slots.append(slot)

        logger.info("Filtered to %d available slots (removed %d conflicts)",
                    len(available_slots), len(candidate_slots) - len(available_slots))
        return available_slots

    def _score_slots(
        self,
        available_slots: list[TimeSlot],
        existing_events: list,
        working_hours_start: int
    ) -> list[TimeSlot]:
        """Score available slots based on preferences and buffer time."""
        scored_slots = []

        for slot in available_slots:
            score = 0.0
            slot_start = slot.start
            slot_end = slot.end

            # Preference 1: Morning slots score higher (9-12 is prime time)
            if slot_start.hour >= working_hours_start and slot_start.hour < working_hours_start + 3:
                score += 2.0
            # Afternoon slots get lower score
            elif slot_start.hour >= working_hours_start + 3:
                score += 1.0

            # Preference 2: Slots with buffer time around them score higher
            buffer_score = self._calculate_buffer_score(slot_start, slot_end, existing_events)
            score += buffer_score

            # Preference 3: Earlier in the day slightly preferred
            score += (working_hours_start + 8 - slot_start.hour) * 0.1

            # Update the TimeSlot with the score
            slot.score = score
            scored_slots.append(slot)

        logger.info("Scored %d slots (max score: %.2f)",
                    len(scored_slots), max((s.score for s in scored_slots), default=0))
        return scored_slots

    def _calculate_buffer_score(
        self,
        slot_start: datetime,
        slot_end: datetime,
        existing_events: list
    ) -> float:
        """Calculate score based on buffer time before and after the slot."""
        buffer_score = 0.0
        buffer_threshold = timedelta(minutes=30)

        # Find events immediately before and after
        events_before = []
        events_after = []

        for event in existing_events:
            if event.end <= slot_start:
                events_before.append(event)
            elif event.start >= slot_end:
                events_after.append(event)

        # Score buffer before
        if events_before:
            last_event_before = max(events_before, key=lambda e: e.end)
            time_since_last = slot_start - last_event_before.end
            if time_since_last >= buffer_threshold:
                buffer_score += 1.5
            elif time_since_last >= timedelta(minutes=15):
                buffer_score += 0.75
        else:
            # No event before, give bonus
            buffer_score += 1.5

        # Score buffer after
        if events_after:
            next_event_after = min(events_after, key=lambda e: e.start)
            time_until_next = next_event_after.start - slot_end
            if time_until_next >= buffer_threshold:
                buffer_score += 1.5
            elif time_until_next >= timedelta(minutes=15):
                buffer_score += 0.75
        else:
            # No event after, give bonus
            buffer_score += 1.5

        return buffer_score
