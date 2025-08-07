"""Memory repository — per-user key-value store in MongoDB."""

from datetime import datetime
from typing import Any, Dict, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase


class MemoryRepository:
    """Async MongoDB repository for user memory / preferences."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["memory"]

    async def get(self, user_id: str, key: str) -> Optional[Any]:
        """Get a single memory value."""
        doc = await self.collection.find_one({"user_id": user_id, "key": key})
        return doc["value"] if doc else None

    async def set(self, user_id: str, key: str, value: Any) -> None:
        """Upsert a memory entry."""
        await self.collection.update_one(
            {"user_id": user_id, "key": key},
            {
                "$set": {
                    "value": value,
                    "updated_at": datetime.utcnow(),
                },
                "$setOnInsert": {
                    "user_id": user_id,
                    "key": key,
                },
            },
            upsert=True,
        )

    async def delete(self, user_id: str, key: str) -> bool:
        """Delete a memory entry. Returns True if something was deleted."""
        result = await self.collection.delete_one({"user_id": user_id, "key": key})
        return result.deleted_count > 0

    async def get_all_for_user(self, user_id: str) -> Dict[str, Any]:
        """Return all memory entries for a user as a dict."""
        cursor = self.collection.find({"user_id": user_id})
        out: Dict[str, Any] = {}
        async for doc in cursor:
            out[doc["key"]] = doc["value"]
        return out
