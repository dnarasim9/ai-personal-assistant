"""Reminders routes — direct Apple Reminders CRUD (bypass AI)."""

from fastapi import APIRouter, Depends, Request

from grogu.domain.entities import Reminder, User
from grogu.models.schemas import CreateReminderRequest, ReminderResponse

from .dependencies import get_current_user

router = APIRouter(prefix="/api/v1/reminders", tags=["Reminders"])


@router.get("/", response_model=list[ReminderResponse])
async def list_reminders(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> list[ReminderResponse]:
    """List all reminders."""
    client = request.app.state.reminders_client
    reminders = await client.get_reminders()
    return [
        ReminderResponse(
            uid=r.uid,
            title=r.title,
            due_date=r.due_date,
            completed=r.completed,
        )
        for r in reminders
    ]


@router.post("/", response_model=ReminderResponse, status_code=201)
async def create_reminder(
    request: Request,
    body: CreateReminderRequest,
    current_user: User = Depends(get_current_user),
) -> ReminderResponse:
    """Create a new reminder."""
    client = request.app.state.reminders_client
    reminder = Reminder(title=body.title, due_date=body.due_date)
    uid = await client.create_reminder(reminder)
    return ReminderResponse(
        uid=uid,
        title=reminder.title,
        due_date=reminder.due_date,
        completed=False,
    )
