import logging
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from grogu.core.exceptions import AuthenticationError
from grogu.domain.entities import User
from grogu.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


class AuthService:
    """Authentication service for user registration, login, and token management."""

    def __init__(
        self,
        user_repo: UserRepository,
        secret_key: str,
        algorithm: str = "HS256",
        expiration_minutes: int = 1440,  # 24 hours
    ):
        """Initialize the authentication service.

        Args:
            user_repo: Repository for user data
            secret_key: Secret key for JWT signing
            algorithm: JWT algorithm (default: HS256)
            expiration_minutes: JWT token expiration time in minutes
        """
        self.user_repo = user_repo
        self.secret_key = secret_key
        self.algorithm = algorithm
        self.expiration_minutes = expiration_minutes
        self._pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(algorithm={self.algorithm}, expiration_minutes={self.expiration_minutes})"

    async def register(
        self,
        email: str,
        name: str,
        password: str,
        timezone: str,
    ) -> User:
        """Register a new user.

        Args:
            email: User's email address
            name: User's full name
            password: Plain text password (will be hashed)
            timezone: User's timezone (e.g., "America/New_York")

        Returns:
            Created User entity

        Raises:
            AuthenticationError: If email already exists or validation fails
        """
        try:
            # Check if user already exists
            existing_user = await self.user_repo.get_by_email(email)
            if existing_user:
                raise AuthenticationError(f"User with email {email} already exists")

            # Validate inputs
            if not email or "@" not in email:
                raise AuthenticationError("Invalid email format")
            if not name or len(name.strip()) == 0:
                raise AuthenticationError("Name cannot be empty")
            if not password or len(password) < 8:
                raise AuthenticationError("Password must be at least 8 characters")

            # Hash password
            hashed_password = self._hash_password(password)

            # Create user (id will be assigned by repository)
            user = User(
                id="",
                email=email,
                name=name,
                hashed_password=hashed_password,
                timezone=timezone,
            )

            # Save to repository
            created_user = await self.user_repo.create_user(user)
            logger.info("User registered: %s", email)

            return created_user

        except AuthenticationError:
            raise
        except Exception as e:
            logger.error("Registration failed for %s: %s", email, str(e))
            raise AuthenticationError(f"Registration failed: {str(e)}") from e

    async def login(self, email: str, password: str) -> str:
        """Authenticate a user and return a JWT token.

        Args:
            email: User's email address
            password: Plain text password

        Returns:
            JWT token string

        Raises:
            AuthenticationError: If credentials are invalid
        """
        try:
            # Get user from repository
            user = await self.user_repo.get_by_email(email)
            if not user:
                logger.warning("Login attempt for non-existent user: %s", email)
                raise AuthenticationError("Invalid email or password")

            # Verify password
            if not self._verify_password(password, user.hashed_password):
                logger.warning("Failed login attempt for user: %s", email)
                raise AuthenticationError("Invalid email or password")

            # Create JWT token
            token = self._create_token(user.id, email)
            logger.info("User logged in: %s", email)

            return token

        except AuthenticationError:
            raise
        except Exception as e:
            logger.error("Login failed for %s: %s", email, str(e))
            raise AuthenticationError(f"Login failed: {str(e)}") from e

    def verify_token(self, token: str) -> dict:
        """Verify a JWT token and return its payload.

        Args:
            token: JWT token string

        Returns:
            Dictionary with payload (user_id, email, exp, etc.)

        Raises:
            AuthenticationError: If token is invalid or expired
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            user_id: str = payload.get("user_id")
            email: str = payload.get("email")

            if user_id is None or email is None:
                raise AuthenticationError("Invalid token structure")

            return payload

        except JWTError as e:
            logger.warning("Token verification failed: %s", str(e))
            raise AuthenticationError("Invalid or expired token") from e
        except Exception as e:
            logger.error("Token verification error: %s", str(e))
            raise AuthenticationError(f"Token verification failed: {str(e)}") from e

    def _hash_password(self, password: str) -> str:
        """Hash a plain text password using bcrypt.

        Args:
            password: Plain text password

        Returns:
            Hashed password string
        """
        return self._pwd_context.hash(password)

    def _verify_password(self, plain: str, hashed: str) -> bool:
        """Verify a plain text password against a hashed password.

        Args:
            plain: Plain text password
            hashed: Hashed password

        Returns:
            True if password matches, False otherwise
        """
        return self._pwd_context.verify(plain, hashed)

    def _create_token(self, user_id: str, email: str) -> str:
        """Create a JWT token for a user.

        Args:
            user_id: User's ID
            email: User's email

        Returns:
            JWT token string
        """
        payload = {
            "user_id": user_id,
            "email": email,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=self.expiration_minutes),
        }
        token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        return token
