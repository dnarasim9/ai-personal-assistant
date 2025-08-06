"""MongoDB connection manager using Motor async driver."""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from grogu.core.config import Settings


class Database:
    """Manages the MongoDB connection lifecycle."""

    def __init__(self) -> None:
        self._client: AsyncIOMotorClient | None = None
        self._db: AsyncIOMotorDatabase | None = None

    async def connect(self, settings: Settings) -> None:
        """Establish connection to MongoDB."""
        self._client = AsyncIOMotorClient(settings.mongodb_uri)
        self._db = self._client[settings.mongodb_database]
        await self._ensure_indexes()

    async def disconnect(self) -> None:
        """Close the MongoDB connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None

    @property
    def db(self) -> AsyncIOMotorDatabase:
        """Get the database instance."""
        if self._db is None:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self._db

    async def _ensure_indexes(self) -> None:
        """Create necessary indexes for performance."""
        db = self.db
        # Users
        await db.users.create_index("email", unique=True)
        # Conversations
        await db.conversations.create_index("user_id")
        await db.conversations.create_index("updated_at")
        # Memory
        await db.memory.create_index("user_id")
        await db.memory.create_index([("user_id", 1), ("key", 1)], unique=True)


# Global singleton
database = Database()
