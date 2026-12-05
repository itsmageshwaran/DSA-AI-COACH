"""Safe entrypoint initialization for a fresh database."""

from __future__ import annotations

import asyncio

from src.infrastructure.database.bootstrap import bootstrap_empty_database
from src.infrastructure.database.engine import engine


async def main() -> None:
    """Create an empty schema once, or reject an incomplete existing schema."""
    try:
        outcome = await bootstrap_empty_database(engine)
        print(f"Database schema: {outcome}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
