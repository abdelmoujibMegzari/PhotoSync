import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

# Must be set before any app module is imported (pydantic-settings reads at class instantiation)
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://photosync:photosync@localhost:5432/photosync_test",
)
os.environ.setdefault("AUTH_TOKEN", "test-token")
os.environ.setdefault("UPLOAD_DIR", "/tmp/photosync_test_uploads")

import asyncio

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from alembic import command
from alembic.config import Config
from database import Base, get_db
from main import app

TEST_DB_URL: str = os.environ["DATABASE_URL"]
AUTH_TOKEN: str = os.environ["AUTH_TOKEN"]
AUTH_HEADERS: dict[str, str] = {"Authorization": f"Bearer {AUTH_TOKEN}"}


def _alembic_upgrade() -> None:
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")


async def _reset_schema() -> None:
    """
    Wipe the test DB schema completely and re-apply all migrations from scratch.

    Drops our tables, the alembic_version tracking table, and any enum types so
    that ``alembic upgrade head`` always runs as if starting from an empty database.
    This handles both a fresh DB and one with a stale/partially-applied schema.
    """
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        # alembic_version is not part of Base.metadata — drop it explicitly so
        # the next upgrade head always starts fresh instead of seeing "already at head"
        await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
        await conn.execute(text("DROP TYPE IF EXISTS devicestatus"))
    await engine.dispose()
    await asyncio.to_thread(_alembic_upgrade)


@pytest_asyncio.fixture(scope="session")
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    await _reset_schema()
    engine = create_async_engine(TEST_DB_URL)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    AsyncClient wired to the FastAPI app with:
    - get_db overridden to use the test session
    - run_cleanup_loop patched to a no-op so the background task doesn't interfere
    - AUTH_HEADERS pre-set; pass headers={} to test unauthenticated calls
    """

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    with patch("main.run_cleanup_loop", new=AsyncMock(return_value=None)):
        app.dependency_overrides[get_db] = override_get_db
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=AUTH_HEADERS,
        ) as c:
            yield c
        app.dependency_overrides.clear()
