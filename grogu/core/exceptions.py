"""Application-level exceptions."""


class GroguError(Exception):
    """Base exception for all Grogu errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class AuthenticationError(GroguError):
    """Raised when authentication fails."""

    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message, status_code=401)


class NotFoundError(GroguError):
    """Raised when a resource is not found."""

    def __init__(self, resource: str = "Resource") -> None:
        super().__init__(f"{resource} not found", status_code=404)


class CalendarIntegrationError(GroguError):
    """Raised when Apple Calendar/Reminders integration fails."""

    def __init__(self, message: str = "Calendar integration error") -> None:
        super().__init__(message, status_code=502)


class SchedulingError(GroguError):
    """Raised when scheduling logic encounters an issue."""

    def __init__(self, message: str = "Scheduling error") -> None:
        super().__init__(message, status_code=422)


class AIEngineError(GroguError):
    """Raised when the AI engine fails."""

    def __init__(self, message: str = "AI engine error") -> None:
        super().__init__(message, status_code=502)
