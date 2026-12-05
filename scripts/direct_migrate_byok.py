"""Explicit idempotent migration script creating the user_ai_credentials table."""

from __future__ import annotations

import asyncio

from src.domain.auth.models import UserAICredential
from src.infrastructure.database.engine import engine


async def main() -> None:
    """Create user_ai_credentials table if missing without modifying existing tables."""
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda sync: UserAICredential.__table__.create(sync, checkfirst=True))
        print("Migration complete: user_ai_credentials verified.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
