"""Exception handlers for Grogu API."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from grogu.core.exceptions import (
    AIEngineError,
    AuthenticationError,
    CalendarIntegrationError,
    GroguError,
    NotFoundError,
    SchedulingError,
)

logger = logging.getLogger(__name__)


def register_error_handlers(app: FastAPI) -> None:
    """Register all exception handlers on the FastAPI app."""

    @app.exception_handler(AuthenticationError)
    async def handle_auth_error(request: Request, exc: AuthenticationError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "authentication_error", "detail": exc.message},
        )

    @app.exception_handler(NotFoundError)
    async def handle_not_found(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "not_found", "detail": exc.message},
        )

    @app.exception_handler(CalendarIntegrationError)
    async def handle_calendar_error(
        request: Request, exc: CalendarIntegrationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "calendar_error", "detail": exc.message},
        )

    @app.exception_handler(SchedulingError)
    async def handle_scheduling_error(request: Request, exc: SchedulingError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "scheduling_error", "detail": exc.message},
        )

    @app.exception_handler(AIEngineError)
    async def handle_ai_error(request: Request, exc: AIEngineError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "ai_engine_error", "detail": exc.message},
        )

    @app.exception_handler(GroguError)
    async def handle_grogu_error(request: Request, exc: GroguError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "server_error", "detail": exc.message},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unexpected error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": "internal_error", "detail": "An unexpected error occurred"},
        )
