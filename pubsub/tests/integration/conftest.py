from collections.abc import AsyncGenerator

import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


@pytest_asyncio.fixture(autouse=True)
async def clean_tables(db_engine: AsyncEngine) -> AsyncGenerator[None, None]:
    """Truncate all tables after each integration test so each test starts clean."""
    yield
    async with db_engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE image_device, images RESTART IDENTITY CASCADE"))
