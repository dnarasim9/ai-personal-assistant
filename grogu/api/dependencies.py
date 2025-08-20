"""FastAPI dependency injection for Grogu API."""

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from grogu.core.exceptions import AuthenticationError
from grogu.domain.entities import User

security = HTTPBearer()


async def get_auth_service(request: Request):
    """Get the auth service instance from app state."""
    return request.app.state.auth_service


async def get_chat_service(request: Request):
    """Get the chat service instance from app state."""
    return request.app.state.chat_service


async def get_calendar_client(request: Request):
    """Get the Apple calendar client from app state."""
    return request.app.state.calendar_client


async def get_reminders_client(request: Request):
    """Get the Apple reminders client from app state."""
    return request.app.state.reminders_client


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> User:
    """Verify JWT token and return the current user."""
    auth_service = request.app.state.auth_service
    user_repo = request.app.state.user_repo

    try:
        payload = auth_service.verify_token(credentials.credentials)
        user_id = payload.get("user_id")
        if not user_id:
            raise AuthenticationError("Invalid token payload")

        user = await user_repo.get_by_id(user_id)
        if not user:
            raise AuthenticationError("User not found")
        return user

    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"},
        )
