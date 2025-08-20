"""Calendar routes — direct Apple Calendar CRUD (bypass AI)."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request

from grogu.domain.entities import CalendarEvent, User
from grogu.models.schemas import CreateEventRequest, EventResponse

from .dependencies import get_current_user

router = APIRouter(prefix="/api/v1/calendar", tags=["Calendar"])


@router.get("/events", response_model=list[EventResponse])
async def list_events(
    request: Request,
    start: datetime = Query(..., description="Range start"),
    end: datetime = Query(..., description="Range end"),
    current_user: User = Depends(get_current_user),
) -> list[EventResponse]:
    """List calendar events in a date range."""
    client = request.app.state.calendar_client
    events = await client.get_events(start=start, end=end)
    return [
        EventResponse(
            uid=e.uid,
            title=e.title,
            start=e.start,
            end=e.end,
            description=e.description,
            location=e.location,
        )
        for e in events
    ]


@router.post("/events", response_model=EventResponse, status_code=201)
async def create_event(
    request: Request,
    body: CreateEventRequest,
    current_user: User = Depends(get_current_user),
) -> EventResponse:
    """Create a new calendar event."""
    client = request.app.state.calendar_client
    event = CalendarEvent(
        title=body.title,
        start=body.start,
        end=body.end,
        description=body.description,
        location=body.location,
    )
    uid = await client.create_event(event)
    return EventResponse(
        uid=uid,
        title=event.title,
        start=event.start,
        end=event.end,
        description=event.description,
        location=event.location,
    )
