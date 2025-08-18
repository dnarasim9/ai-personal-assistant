"""High-level chat service — orchestrates engine and memory."""

import logging
import re
from typing import Optional

from grogu.ai.engine import ChatResult, ConversationEngine
from grogu.repositories.memory_repository import MemoryRepository

logger = logging.getLogger(__name__)

_TIMEZONE_MAP = {
    "eastern": "America/New_York",
    "central": "America/Chicago",
    "mountain": "America/Denver",
    "pacific": "America/Los_Angeles",
    "utc": "UTC",
}


class ChatService:
    """Delegates to ConversationEngine and persists preference changes."""

    def __init__(self, engine: ConversationEngine, memory_repo: MemoryRepository) -> None:
        self.engine = engine
        self.memory_repo = memory_repo

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(engine={self.engine!r}, memory_repo={self.memory_repo!r})"

    async def process_message(
        self,
        user_id: str,
        message: str,
        conversation_id: Optional[str] = None,
    ) -> ChatResult:
        result = await self.engine.chat(user_id, message, conversation_id)
        await self._detect_preference_updates(user_id, message)
        return result

    async def _detect_preference_updates(self, user_id: str, message: str) -> None:
        """Best-effort extraction of preference changes from user message."""
        try:
            low = message.lower()

            # Timezone
            if "timezone" in low:
                for keyword, tz in _TIMEZONE_MAP.items():
                    if keyword in low:
                        await self.memory_repo.set(user_id, "timezone", tz)
                        logger.info("Updated timezone for %s → %s", user_id, tz)
                        break

            # Working hours
            match = re.search(r"(\d{1,2})\s*(?:am|AM)?\s*[-–to]+\s*(\d{1,2})\s*(?:pm|PM)?", low)
            if match and ("working" in low or "work hour" in low):
                start, end = int(match.group(1)), int(match.group(2))
                if 0 <= start <= 23 and 0 <= end <= 23:
                    await self.memory_repo.set(user_id, "working_hours_start", start)
                    await self.memory_repo.set(user_id, "working_hours_end", end)
                    logger.info("Updated working hours for %s → %d–%d", user_id, start, end)

        except Exception:
            logger.warning("Preference extraction failed", exc_info=True)
