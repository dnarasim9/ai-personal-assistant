"""User repository — async CRUD for the users collection."""

from datetime import datetime
from typing import Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from grogu.domain.entities import User


class UserRepository:
    """Async MongoDB repository for User entities."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["users"]

    async def create_user(self, user: User) -> User:
        """Insert a new user and return it with the generated ID."""
        doc = {
            "email": user.email,
            "name": user.name,
            "hashed_password": user.hashed_password,
            "timezone": user.timezone,
            "working_hours_start": user.working_hours_start,
            "working_hours_end": user.working_hours_end,
            "created_at": user.created_at or datetime.utcnow(),
        }
        result = await self.collection.insert_one(doc)
        user.id = str(result.inserted_id)
        return user

    async def get_by_email(self, email: str) -> Optional[User]:
        """Find a user by email address."""
        doc = await self.collection.find_one({"email": email})
        return self._to_entity(doc) if doc else None

    async def get_by_id(self, user_id: str) -> Optional[User]:
        """Find a user by ID."""
        try:
            doc = await self.collection.find_one({"_id": ObjectId(user_id)})
            return self._to_entity(doc) if doc else None
        except Exception:
            return None

    async def update_preferences(
        self,
        user_id: str,
        timezone: Optional[str] = None,
        working_hours_start: Optional[int] = None,
        working_hours_end: Optional[int] = None,
    ) -> Optional[User]:
        """Update scheduling preferences for a user."""
        updates: dict = {}
        if timezone is not None:
            updates["timezone"] = timezone
        if working_hours_start is not None:
            updates["working_hours_start"] = working_hours_start
        if working_hours_end is not None:
            updates["working_hours_end"] = working_hours_end
        if not updates:
            return await self.get_by_id(user_id)

        doc = await self.collection.find_one_and_update(
            {"_id": ObjectId(user_id)},
            {"$set": updates},
            return_document=True,
        )
        return self._to_entity(doc) if doc else None

    # ------------------------------------------------------------------

    @staticmethod
    def _to_entity(doc: dict) -> User:
        return User(
            id=str(doc["_id"]),
            email=doc["email"],
            name=doc["name"],
            hashed_password=doc.get("hashed_password", ""),
            timezone=doc.get("timezone", "America/Los_Angeles"),
            working_hours_start=doc.get("working_hours_start", 9),
            working_hours_end=doc.get("working_hours_end", 17),
            created_at=doc.get("created_at", datetime.utcnow()),
        )
