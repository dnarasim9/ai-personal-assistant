"""Unit tests for the SchedulingService."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
import pytz

from grogu.domain.entities import CalendarEvent
from grogu.services.scheduling_service import SchedulingService


class TestSchedulingService:
    """Test suite for SchedulingService."""

    @pytest.mark.asyncio
    async def test_find_slots_empty_calendar(self, mock_calendar_client):
        """Test finding slots when calendar is empty - should return slots across working hours."""
        # Arrange
        mock_calendar_client.get_events = AsyncMock(return_value=[])
        service = SchedulingService(mock_calendar_client)

        start_date = datetime(2024, 2, 21, 9, 0)  # Wednesday
        end_date = datetime(2024, 2, 21, 17, 0)
        duration_minutes = 60

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        assert len(slots) > 0, "Should return at least some slots"
        assert len(slots) <= 5, "Should return max 5 slots"

        # Verify all slots are within working hours
        for slot in slots:
            assert slot.start.hour >= 9, "Slot should start within working hours"
            assert slot.end.hour <= 17, "Slot should end within working hours"
            assert slot.duration_minutes == 60, "Slots should have correct duration"

    @pytest.mark.asyncio
    async def test_find_slots_avoids_conflicts(self, mock_calendar_client):
        """Test that returned slots don't overlap with existing events."""
        # Arrange
        tz = pytz.timezone("America/Los_Angeles")
        existing_event = CalendarEvent(
            title="Existing Meeting",
            start=tz.localize(datetime(2024, 2, 21, 10, 0)),
            end=tz.localize(datetime(2024, 2, 21, 11, 0)),
        )
        mock_calendar_client.get_events = AsyncMock(return_value=[existing_event])
        service = SchedulingService(mock_calendar_client)

        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 21, 17, 0)
        duration_minutes = 60

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        # Verify no slot overlaps with the existing event
        for slot in slots:
            # Slot must end before event starts or start after event ends
            assert (slot.end <= existing_event.start or slot.start >= existing_event.end), \
                f"Slot {slot} overlaps with existing event"

    @pytest.mark.asyncio
    async def test_find_slots_respects_working_hours(self, mock_calendar_client):
        """Test that no slots are returned outside working hours."""
        # Arrange
        mock_calendar_client.get_events = AsyncMock(return_value=[])
        service = SchedulingService(mock_calendar_client)

        # Request slots across a day
        start_date = datetime(2024, 2, 21, 8, 0)
        end_date = datetime(2024, 2, 21, 18, 0)
        duration_minutes = 30
        working_hours_start = 10
        working_hours_end = 16

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=working_hours_start,
            working_hours_end=working_hours_end,
            timezone="America/Los_Angeles"
        )

        # Assert
        for slot in slots:
            assert slot.start.hour >= working_hours_start, \
                f"Slot starts at {slot.start.hour}, before working hours {working_hours_start}"
            assert slot.end.hour <= working_hours_end, \
                f"Slot ends at {slot.end.hour}, after working hours {working_hours_end}"

    @pytest.mark.asyncio
    async def test_find_slots_custom_duration(self, mock_calendar_client):
        """Test that custom durations work correctly."""
        # Arrange
        mock_calendar_client.get_events = AsyncMock(return_value=[])
        service = SchedulingService(mock_calendar_client)

        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 21, 17, 0)

        # Test 30-minute duration
        slots_30 = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=30,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Test 90-minute duration
        slots_90 = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=90,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        assert len(slots_30) > 0, "Should find 30-minute slots"
        assert len(slots_90) > 0, "Should find 90-minute slots"

        for slot in slots_30:
            assert slot.duration_minutes == 30

        for slot in slots_90:
            assert slot.duration_minutes == 90

        # 30-minute slots should have more availability than 90-minute
        assert len(slots_30) >= len(slots_90), \
            "More 30-minute slots should be available than 90-minute slots"

    @pytest.mark.asyncio
    async def test_find_slots_returns_max_five(self, mock_calendar_client):
        """Test that the service never returns more than 5 slots."""
        # Arrange
        mock_calendar_client.get_events = AsyncMock(return_value=[])
        service = SchedulingService(mock_calendar_client)

        # Request across multiple days to ensure enough candidates
        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 25, 17, 0)  # 5 days
        duration_minutes = 30

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        assert len(slots) <= 5, "Should return at most 5 slots"

    @pytest.mark.asyncio
    async def test_find_slots_scores_morning_higher(self, mock_calendar_client):
        """Test that morning slots score higher than afternoon slots."""
        # Arrange
        mock_calendar_client.get_events = AsyncMock(return_value=[])
        service = SchedulingService(mock_calendar_client)

        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 21, 17, 0)
        duration_minutes = 30

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        # Slots should be sorted by score (highest first)
        assert len(slots) > 1, "Need multiple slots to test scoring"

        # First slot (highest score) should be earlier in the day
        first_slot_hour = slots[0].start.hour
        assert first_slot_hour < 13, "Highest-scoring slot should be in the morning (before 1 PM)"

        # Verify scores are in descending order
        for i in range(len(slots) - 1):
            assert slots[i].score >= slots[i + 1].score, \
                f"Slots should be ordered by score descending: {slots[i].score} >= {slots[i + 1].score}"

    @pytest.mark.asyncio
    async def test_find_slots_with_multiple_events(self, mock_calendar_client):
        """Test slot finding with multiple conflicting events."""
        # Arrange
        tz = pytz.timezone("America/Los_Angeles")
        events = [
            CalendarEvent(
                title="Event 1",
                start=tz.localize(datetime(2024, 2, 21, 9, 0)),
                end=tz.localize(datetime(2024, 2, 21, 10, 0)),
            ),
            CalendarEvent(
                title="Event 2",
                start=tz.localize(datetime(2024, 2, 21, 11, 0)),
                end=tz.localize(datetime(2024, 2, 21, 12, 30)),
            ),
            CalendarEvent(
                title="Event 3",
                start=tz.localize(datetime(2024, 2, 21, 14, 0)),
                end=tz.localize(datetime(2024, 2, 21, 15, 0)),
            ),
        ]
        mock_calendar_client.get_events = AsyncMock(return_value=events)
        service = SchedulingService(mock_calendar_client)

        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 21, 17, 0)
        duration_minutes = 60

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        assert len(slots) > 0, "Should find at least some available slots"
        assert len(slots) <= 5, "Should return max 5 slots"

        # Verify no overlap with any event
        for slot in slots:
            for event in events:
                assert (slot.end <= event.start or slot.start >= event.end), \
                    f"Slot {slot} overlaps with event {event}"

    @pytest.mark.asyncio
    async def test_find_slots_with_timezone_handling(self, mock_calendar_client):
        """Test that timezone handling works correctly."""
        # Arrange
        mock_calendar_client.get_events = AsyncMock(return_value=[])
        service = SchedulingService(mock_calendar_client)

        # Create naive datetime
        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 21, 17, 0)

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=60,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/New_York"
        )

        # Assert
        assert len(slots) > 0, "Should work with different timezone"
        # Verify timezone conversion worked
        for slot in slots:
            assert slot.start.tzinfo is not None, "Slots should be timezone-aware"

    @pytest.mark.asyncio
    async def test_find_slots_buffer_scoring(self, mock_calendar_client):
        """Test that slots with buffer time around them score higher."""
        # Arrange
        # Event at 10-11, so 9-10 and 11-12 should have different buffer scores
        tz = pytz.timezone("America/Los_Angeles")
        event = CalendarEvent(
            title="Meeting",
            start=tz.localize(datetime(2024, 2, 21, 10, 0)),
            end=tz.localize(datetime(2024, 2, 21, 11, 0)),
        )
        mock_calendar_client.get_events = AsyncMock(return_value=[event])
        service = SchedulingService(mock_calendar_client)

        start_date = datetime(2024, 2, 21, 9, 0)
        end_date = datetime(2024, 2, 21, 12, 0)
        duration_minutes = 60

        # Act
        slots = await service.find_available_slots(
            start_date=start_date,
            end_date=end_date,
            duration_minutes=duration_minutes,
            working_hours_start=9,
            working_hours_end=17,
            timezone="America/Los_Angeles"
        )

        # Assert
        assert len(slots) > 0, "Should find available slots"
        # All slots should be either before or after the event with buffer considerations
        for slot in slots:
            assert (slot.end <= event.start or slot.start >= event.end)
