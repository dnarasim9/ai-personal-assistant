"""Authentication routes."""

from fastapi import APIRouter, Depends

from grogu.domain.entities import User
from grogu.models.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from grogu.services.auth_service import AuthService

from .dependencies import get_auth_service, get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse)
async def register(
    body: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Register a new user and return a JWT token."""
    user = await auth_service.register(
        email=body.email,
        name=body.name,
        password=body.password,
        timezone=body.timezone,
    )
    token = auth_service._create_token(user.id, user.email)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Authenticate and return a JWT token."""
    token = await auth_service.login(body.email, body.password)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Get current authenticated user info."""
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        timezone=current_user.timezone,
        working_hours_start=current_user.working_hours_start,
        working_hours_end=current_user.working_hours_end,
    )
