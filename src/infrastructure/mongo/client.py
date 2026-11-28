"""Async MongoDB connection lifecycle, health checks, and query-pattern index management."""

from __future__ import annotations

import asyncio
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from src.core.config.settings import settings
from src.core.logging.logger import logger


class MongoClientManager:
    """Singleton manager for Motor async MongoDB client."""

    _instance: MongoClientManager | None = None
    _client: AsyncIOMotorClient[dict[str, Any]] | None = None
    _override_db: Any = None

    @classmethod
    def get_instance(cls) -> MongoClientManager:
        """Return singleton MongoClientManager instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def set_override_db(self, db: Any | None) -> None:
        """Allow tests to inject an isolated test database implementation."""
        self._override_db = db

    def set_client_for_test(self, client: Any | None) -> Any | None:
        """Replace active Motor client reference in tests and return prior client."""
        prev = self._client
        self._client = client
        return prev

    async def initialize(self) -> None:
        """Initialize Motor client and create required indexes when MongoDB is reachable."""
        if self._client is not None:
            return
        try:
            self._client = AsyncIOMotorClient(
                settings.mongodb_url,
                serverSelectionTimeoutMS=2000,
                connectTimeoutMS=2000,
                socketTimeoutMS=3000,
            )
            await asyncio.wait_for(self._client.admin.command("ping"), timeout=2.0)
            await self.ensure_indexes()
            logger.info("MongoDB analytics connection established", db=settings.mongodb_db_name)
        except Exception as exc:
            logger.warning(
                "MongoDB unavailable at startup; analytics endpoints will report 503 until connected.",
                error=str(exc),
            )

    async def ensure_indexes(self) -> None:
        """Create idempotent indexes aligned with analytics query patterns."""
        db = self.get_database()
        if db is None:
            return
        sessions = db["learning_sessions"]
        events = db["learning_session_events"]

        await sessions.create_index(
            [("user_id", ASCENDING), ("updated_at", DESCENDING)],
            name="idx_sessions_user_updated",
        )
        await sessions.create_index([("user_id", ASCENDING), ("concept", ASCENDING)], name="idx_sessions_user_concept")

        await events.create_index([("session_id", ASCENDING), ("timestamp", ASCENDING)], name="idx_events_session_ts")
        await events.create_index(
            [("user_id", ASCENDING), ("concept", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_events_user_concept_ts",
        )
        await events.create_index([("user_id", ASCENDING), ("event_type", ASCENDING)], name="idx_events_user_type")

    def get_database(self) -> AsyncIOMotorDatabase[dict[str, Any]] | Any | None:
        """Return active MongoDB database handle or None."""
        if self._override_db is not None:
            return self._override_db
        if self._client is None:
            return None
        return self._client[settings.mongodb_db_name]

    async def check_health(self) -> str:
        """Ping MongoDB and return 'connected' or 'unavailable'."""
        if self._override_db is not None:
            return "connected"
        if self._client is None:
            return "unavailable"
        try:
            await asyncio.wait_for(self._client.admin.command("ping"), timeout=1.5)
            return "connected"
        except Exception:
            return "unavailable"

    async def close(self) -> None:
        """Close Motor client connections."""
        if self._client is not None:
            self._client.close()
            self._client = None


mongo_manager = MongoClientManager.get_instance()


async def init_mongo() -> None:
    """Lifespan hook to initialize MongoDB connection and indexes."""
    await mongo_manager.initialize()


async def close_mongo() -> None:
    """Lifespan hook to close MongoDB connection."""
    await mongo_manager.close()
