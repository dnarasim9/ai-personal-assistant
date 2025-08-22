"""Grogu v1 — Application entry point and FastAPI bootstrap."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from openai import AsyncOpenAI

from grogu.ai.engine import ConversationEngine
from grogu.ai.tool_registry import ToolRegistry
from grogu.ai.tools import (
    CreateCalendarEventTool,
    CreateReminderTool,
    GetCalendarEventsTool,
    GetRemindersTool,
    SuggestTimeSlotsTool,
)
from grogu.api.error_handlers import register_error_handlers
from grogu.api.routes_auth import router as auth_router
from grogu.api.routes_calendar import router as calendar_router
from grogu.api.routes_chat import router as chat_router
from grogu.api.routes_reminders import router as reminders_router
from grogu.core.config import Settings, get_settings
from grogu.core.database import database
from grogu.integrations.apple_calendar import AppleCalendarClient
from grogu.integrations.apple_reminders import AppleRemindersClient
from grogu.repositories.conversation_repository import ConversationRepository
from grogu.repositories.memory_repository import MemoryRepository
from grogu.repositories.user_repository import UserRepository
from grogu.services.auth_service import AuthService
from grogu.services.chat_service import ChatService
from grogu.services.scheduling_service import SchedulingService

logger = logging.getLogger(__name__)


def _configure_logging(level: str) -> None:
    """Set up structured logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _build_tool_registry(
    calendar_client: AppleCalendarClient,
    reminders_client: AppleRemindersClient,
    scheduling_service: SchedulingService,
) -> ToolRegistry:
    """Register all AI tools."""
    registry = ToolRegistry()
    registry.register(CreateCalendarEventTool(calendar_client))
    registry.register(GetCalendarEventsTool(calendar_client))
    registry.register(CreateReminderTool(reminders_client))
    registry.register(GetRemindersTool(reminders_client))
    registry.register(SuggestTimeSlotsTool(scheduling_service))
    return registry


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan — startup and shutdown logic."""
    settings: Settings = get_settings()
    _configure_logging(settings.log_level)
    logger.info("Starting Grogu v1...")

    # --- Database ---
    await database.connect(settings)
    logger.info("Connected to MongoDB")

    # --- Repositories ---
    user_repo = UserRepository(database.db)
    conversation_repo = ConversationRepository(database.db)
    memory_repo = MemoryRepository(database.db)

    # --- Apple Integrations ---
    calendar_client = AppleCalendarClient(
        url=settings.apple_caldav_url,
        username=settings.apple_caldav_username,
        password=settings.apple_caldav_app_password,
    )
    reminders_client = AppleRemindersClient(
        url=settings.apple_caldav_url,
        username=settings.apple_caldav_username,
        password=settings.apple_caldav_app_password,
    )

    try:
        await calendar_client.connect()
        await reminders_client.connect()
        logger.info("Connected to Apple CalDAV services")
    except Exception:
        logger.warning(
            "Apple CalDAV connection failed — running in offline mode. "
            "Calendar/reminder features will be unavailable."
        )

    # --- Services ---
    scheduling_service = SchedulingService(calendar_client)
    tool_registry = _build_tool_registry(calendar_client, reminders_client, scheduling_service)

    openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    conversation_engine = ConversationEngine(
        openai_client=openai_client,
        model=settings.openai_model,
        tool_registry=tool_registry,
        conversation_repo=conversation_repo,
        memory_repo=memory_repo,
    )

    auth_service = AuthService(
        user_repo=user_repo,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expiration_minutes=settings.jwt_expiration_minutes,
    )
    chat_service = ChatService(engine=conversation_engine, memory_repo=memory_repo)

    # --- Store on app.state for dependency injection ---
    app.state.settings = settings
    app.state.auth_service = auth_service
    app.state.chat_service = chat_service
    app.state.calendar_client = calendar_client
    app.state.reminders_client = reminders_client
    app.state.user_repo = user_repo

    logger.info("Grogu v1 is ready!")
    yield

    # --- Shutdown ---
    logger.info("Shutting down Grogu v1...")
    await database.disconnect()
    logger.info("Disconnected from MongoDB")


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(
        title="Grogu v1",
        description="Intelligent Scheduling Copilot — AI-powered personal assistant",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Register routes
    app.include_router(auth_router)
    app.include_router(chat_router)
    app.include_router(calendar_router)
    app.include_router(reminders_router)

    # Register error handlers
    register_error_handlers(app)

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict:
        return {"status": "healthy", "service": "grogu", "version": "1.0.0"}

    return app


# Uvicorn entry point
app = create_app()
