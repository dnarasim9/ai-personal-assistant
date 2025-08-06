"""Application configuration using Pydantic Settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration loaded from environment variables."""

    # MongoDB
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "grogu"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 1440

    # Apple CalDAV
    apple_caldav_url: str = "https://caldav.icloud.com"
    apple_caldav_username: str = ""
    apple_caldav_app_password: str = ""

    # Scheduling Defaults
    default_timezone: str = "America/Los_Angeles"
    working_hours_start: int = 9
    working_hours_end: int = 17
    slot_duration_minutes: int = 60

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


def get_settings() -> Settings:
    """Factory for settings singleton."""
    return Settings()
