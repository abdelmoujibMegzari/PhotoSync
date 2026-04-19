import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from config import settings
from database import engine
from routes.publisher import router as publisher_router
from routes.subscriber import router as subscriber_router
from schemas import HealthResponse
from tasks.cleanup import run_cleanup_loop

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

    cleanup_task = asyncio.create_task(run_cleanup_loop())

    yield

    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass

    await engine.dispose()


app = FastAPI(title="PhotoSync PubSub", lifespan=lifespan)

app.include_router(publisher_router)
app.include_router(subscriber_router)


@app.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")
