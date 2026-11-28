"""Idempotent direct SQLite migration script for Phase 4+ tables (scheduled jobs, OAuth, uploads, webhooks)."""

from __future__ import annotations

import asyncio

from src.infrastructure.database.engine import engine
from src.infrastructure.database.models import Base


async def run_migration() -> None:
    """Create any missing tables cleanly without disturbing existing rows."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("OK: Phase 4+ tables synchronized.")


if __name__ == "__main__":
    asyncio.run(run_migration())
