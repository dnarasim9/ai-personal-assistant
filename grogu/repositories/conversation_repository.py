"""Conversation repository — async CRUD for conversations collection."""

from datetime import datetime
from typing import List, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from grogu.domain.entities import Conversation, Message, MessageRole


class ConversationRepository:
    """Async MongoDB repository for Conversation entities."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["conversations"]

    async def create(self, user_id: str) -> Conversation:
        """Create an empty conversation for a user."""
        now = datetime.utcnow()
        doc = {
            "user_id": user_id,
            "messages": [],
            "created_at": now,
            "updated_at": now,
        }
        result = await self.collection.insert_one(doc)
        return Conversation(
            id=str(result.inserted_id),
            user_id=user_id,
            messages=[],
            created_at=now,
            updated_at=now,
        )

    async def get_by_id(self, conversation_id: str) -> Optional[Conversation]:
        """Retrieve a conversation by ID."""
        try:
            doc = await self.collection.find_one({"_id": ObjectId(conversation_id)})
            return self._to_entity(doc) if doc else None
        except Exception:
            return None

    async def add_message(self, conversation_id: str, message: Message) -> None:
        """Append a message to an existing conversation."""
        msg_doc = {
            "role": message.role.value,
            "content": message.content,
            "tool_call_id": message.tool_call_id,
            "timestamp": message.timestamp or datetime.utcnow(),
        }
        await self.collection.update_one(
            {"_id": ObjectId(conversation_id)},
            {
                "$push": {"messages": msg_doc},
                "$set": {"updated_at": datetime.utcnow()},
            },
        )

    async def get_messages(self, conversation_id: str) -> List[Message]:
        """Return all messages for a conversation."""
        doc = await self.collection.find_one(
            {"_id": ObjectId(conversation_id)},
            {"messages": 1},
        )
        if not doc:
            return []
        return [self._msg_from_doc(m) for m in doc.get("messages", [])]

    async def list_by_user(
        self, user_id: str, skip: int = 0, limit: int = 20
    ) -> List[Conversation]:
        """List conversations for a user with pagination."""
        cursor = (
            self.collection.find({"user_id": user_id})
            .sort("updated_at", -1)
            .skip(skip)
            .limit(limit)
        )
        return [self._to_entity(doc) async for doc in cursor]

    # ------------------------------------------------------------------

    @staticmethod
    def _msg_from_doc(doc: dict) -> Message:
        return Message(
            role=MessageRole(doc["role"]),
            content=doc.get("content", ""),
            tool_call_id=doc.get("tool_call_id"),
            timestamp=doc.get("timestamp", datetime.utcnow()),
        )

    @classmethod
    def _to_entity(cls, doc: dict) -> Conversation:
        return Conversation(
            id=str(doc["_id"]),
            user_id=doc["user_id"],
            messages=[cls._msg_from_doc(m) for m in doc.get("messages", [])],
            created_at=doc.get("created_at", datetime.utcnow()),
            updated_at=doc.get("updated_at", datetime.utcnow()),
        )
