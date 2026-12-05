"""Fresh database initialization and existing schema safeguards."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from src.infrastructure.database.bootstrap import bootstrap_empty_database
from src.infrastructure.database.models import Base


@pytest.mark.anyio
async def test_bootstrap_creates_only_empty_schema(tmp_path: Path) -> None:
    """A fresh database is initialized once and a repeated startup keeps its data."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'fresh.sqlite'}")
    try:
        assert await bootstrap_empty_database(engine) == "created"
        async with engine.begin() as connection:
            tables = set(await connection.run_sync(lambda sync: inspect(sync).get_table_names()))
            assert set(Base.metadata.tables) <= tables
            await connection.execute(
                text(
                    "INSERT INTO roles (id, name, created_at, updated_at) VALUES "
                    "('test-role', 'student', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
        assert await bootstrap_empty_database(engine) == "existing"
        async with engine.connect() as connection:
            assert (await connection.execute(text("SELECT count(*) FROM roles"))).scalar_one() == 1
    finally:
        await engine.dispose()


@pytest.mark.anyio
async def test_bootstrap_rejects_incomplete_existing_schema(tmp_path: Path) -> None:
    """Partial installations fail without silent table creation or data changes."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'partial.sqlite'}")
    try:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE TABLE untouched (id INTEGER PRIMARY KEY)"))
        with pytest.raises(RuntimeError, match="Existing database is missing tables"):
            await bootstrap_empty_database(engine)
        async with engine.connect() as connection:
            tables = set(await connection.run_sync(lambda sync: inspect(sync).get_table_names()))
            assert tables == {"untouched"}
    finally:
        await engine.dispose()
