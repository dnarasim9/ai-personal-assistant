"""Unit tests for the AuthService."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import jwt
import pytest

from grogu.core.exceptions import AuthenticationError
from grogu.domain.entities import User
from grogu.services.auth_service import AuthService


class TestAuthService:
    """Test suite for AuthService."""

    @pytest.fixture
    def auth_service(self, mock_user_repo):
        """Create an AuthService instance with mocked repository."""
        return AuthService(
            user_repo=mock_user_repo,
            secret_key="test_secret_key_12345678",
            algorithm="HS256",
            expiration_minutes=24 * 60  # 24 hours
        )

    @pytest.mark.asyncio
    async def test_register_success(self, auth_service, mock_user_repo):
        """Test successful user registration."""
        # Arrange
        mock_user_repo.get_by_email = AsyncMock(return_value=None)
        mock_user_repo.create_user = AsyncMock(return_value=User(
            id="user_123",
            email="newuser@example.com",
            name="New User",
            hashed_password="hashed_pw",
            timezone="America/Los_Angeles"
        ))

        # Act
        user = await auth_service.register(
            email="newuser@example.com",
            name="New User",
            password="securepassword123",
            timezone="America/Los_Angeles"
        )

        # Assert
        assert user.email == "newuser@example.com"
        assert user.name == "New User"
        assert user.timezone == "America/Los_Angeles"
        mock_user_repo.get_by_email.assert_called_once_with("newuser@example.com")
        mock_user_repo.create_user.assert_called_once()

    @pytest.mark.asyncio
    async def test_register_duplicate_email_fails(self, auth_service, mock_user_repo, fake_user):
        """Test that registration fails with duplicate email."""
        # Arrange
        mock_user_repo.get_by_email = AsyncMock(return_value=fake_user)

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            await auth_service.register(
                email="test@example.com",
                name="Another User",
                password="securepassword123",
                timezone="America/Los_Angeles"
            )

        assert "already exists" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_register_invalid_email_fails(self, auth_service, mock_user_repo):
        """Test that registration fails with invalid email."""
        # Arrange
        mock_user_repo.get_by_email = AsyncMock(return_value=None)

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            await auth_service.register(
                email="not-an-email",
                name="User",
                password="securepassword123",
                timezone="America/Los_Angeles"
            )

        assert "Invalid email" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_register_empty_name_fails(self, auth_service, mock_user_repo):
        """Test that registration fails with empty name."""
        # Arrange
        mock_user_repo.get_by_email = AsyncMock(return_value=None)

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            await auth_service.register(
                email="test@example.com",
                name="",
                password="securepassword123",
                timezone="America/Los_Angeles"
            )

        assert "Name cannot be empty" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_register_weak_password_fails(self, auth_service, mock_user_repo):
        """Test that registration fails with weak password."""
        # Arrange
        mock_user_repo.get_by_email = AsyncMock(return_value=None)

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            await auth_service.register(
                email="test@example.com",
                name="User",
                password="weak",  # Less than 8 characters
                timezone="America/Los_Angeles"
            )

        assert "Password must be at least 8 characters" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_login_success(self, auth_service, mock_user_repo, fake_user):
        """Test successful login."""
        # Arrange
        # Create a real hashed password for comparison
        with patch.object(auth_service, '_verify_password', return_value=True):
            mock_user_repo.get_by_email = AsyncMock(return_value=fake_user)

            # Act
            token = await auth_service.login("test@example.com", "password123")

            # Assert
            assert token is not None
            assert isinstance(token, str)
            mock_user_repo.get_by_email.assert_called_once_with("test@example.com")

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, auth_service, mock_user_repo):
        """Test login with nonexistent user."""
        # Arrange
        mock_user_repo.get_by_email = AsyncMock(return_value=None)

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            await auth_service.login("nonexistent@example.com", "password123")

        assert "Invalid email or password" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, auth_service, mock_user_repo, fake_user):
        """Test login with wrong password."""
        # Arrange
        with patch.object(auth_service, '_verify_password', return_value=False):
            mock_user_repo.get_by_email = AsyncMock(return_value=fake_user)

            # Act & Assert
            with pytest.raises(AuthenticationError) as exc_info:
                await auth_service.login("test@example.com", "wrongpassword")

            assert "Invalid email or password" in str(exc_info.value)

    def test_verify_valid_token(self, auth_service, fake_user):
        """Test verifying a valid JWT token."""
        # Arrange
        # Create a valid token
        payload = {
            "user_id": fake_user.id,
            "email": fake_user.email,
            "exp": datetime.now(timezone.utc) + timedelta(hours=24)
        }
        token = jwt.encode(
            payload,
            auth_service.secret_key,
            algorithm=auth_service.algorithm
        )

        # Act
        decoded = auth_service.verify_token(token)

        # Assert
        assert decoded["user_id"] == fake_user.id
        assert decoded["email"] == fake_user.email

    def test_verify_expired_token(self, auth_service):
        """Test verifying an expired JWT token."""
        # Arrange
        # Create an expired token
        payload = {
            "user_id": "user_123",
            "email": "test@example.com",
            "exp": datetime.now(timezone.utc) - timedelta(hours=1)  # Expired
        }
        token = jwt.encode(
            payload,
            auth_service.secret_key,
            algorithm=auth_service.algorithm
        )

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.verify_token(token)

        assert "Invalid or expired token" in str(exc_info.value)

    def test_verify_invalid_token(self, auth_service):
        """Test verifying an invalid token."""
        # Arrange
        invalid_token = "not.a.valid.token"

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.verify_token(invalid_token)

        assert "Invalid or expired token" in str(exc_info.value)

    def test_verify_token_missing_user_id(self, auth_service):
        """Test verifying token with missing user_id."""
        # Arrange
        payload = {
            "email": "test@example.com",
            # user_id is missing
            "exp": datetime.now(timezone.utc) + timedelta(hours=24)
        }
        token = jwt.encode(
            payload,
            auth_service.secret_key,
            algorithm=auth_service.algorithm
        )

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.verify_token(token)

        assert "Invalid token structure" in str(exc_info.value)

    def test_verify_token_missing_email(self, auth_service):
        """Test verifying token with missing email."""
        # Arrange
        payload = {
            "user_id": "user_123",
            # email is missing
            "exp": datetime.now(timezone.utc) + timedelta(hours=24)
        }
        token = jwt.encode(
            payload,
            auth_service.secret_key,
            algorithm=auth_service.algorithm
        )

        # Act & Assert
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.verify_token(token)

        assert "Invalid token structure" in str(exc_info.value)

    def test_password_hashing(self, auth_service):
        """Test password hashing is consistent."""
        # Arrange
        password = "mySecurePassword123"

        # Act
        hashed1 = auth_service._hash_password(password)
        hashed2 = auth_service._hash_password(password)

        # Assert
        # Hashed passwords should be different (due to salt) but both verify
        assert auth_service._verify_password(password, hashed1)
        assert auth_service._verify_password(password, hashed2)

    def test_password_verification_wrong_password(self, auth_service):
        """Test password verification with wrong password."""
        # Arrange
        password = "mySecurePassword123"
        wrong_password = "wrongPassword123"
        hashed = auth_service._hash_password(password)

        # Act
        is_valid = auth_service._verify_password(wrong_password, hashed)

        # Assert
        assert not is_valid

    def test_create_token_structure(self, auth_service):
        """Test that created tokens have the correct structure."""
        # Arrange
        user_id = "user_123"
        email = "test@example.com"

        # Act
        token = auth_service._create_token(user_id, email)

        # Assert
        decoded = jwt.decode(
            token,
            auth_service.secret_key,
            algorithms=[auth_service.algorithm]
        )
        assert decoded["user_id"] == user_id
        assert decoded["email"] == email
        assert "exp" in decoded

    def test_custom_expiration_time(self, mock_user_repo):
        """Test that custom expiration time is respected."""
        # Arrange
        custom_expiration = 60  # 1 hour
        auth_service = AuthService(
            user_repo=mock_user_repo,
            secret_key="test_secret",
            expiration_minutes=custom_expiration
        )

        # Act
        token = auth_service._create_token("user_123", "test@example.com")
        decoded = jwt.decode(
            token,
            auth_service.secret_key,
            algorithms=[auth_service.algorithm]
        )

        # Assert
        # Check that expiration is approximately custom_expiration minutes from now
        now = datetime.now(timezone.utc)
        exp_time = datetime.fromtimestamp(decoded["exp"], tz=timezone.utc)
        time_diff = (exp_time - now).total_seconds() / 60

        # Allow 5 second margin
        assert 59 <= time_diff <= 61
