"""Initialize only an empty database; never mutate an existing schema implicitly."""

from __future__ import annotations

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncEngine

from src.infrastructure.database.models import Base


async def bootstrap_empty_database(engine: AsyncEngine) -> str:
    """Create the current schema on an empty database or validate an existing one."""
    async with engine.begin() as connection:
        present = set(await connection.run_sync(lambda sync: inspect(sync).get_table_names()))
        expected = set(Base.metadata.tables)
        if not present:
            await connection.run_sync(Base.metadata.create_all)
            return "created"
        missing = expected - present
        if missing:
            msg = f"Existing database is missing tables: {', '.join(sorted(missing))}. Apply an explicit migration."
            raise RuntimeError(msg)
        return "existing"
