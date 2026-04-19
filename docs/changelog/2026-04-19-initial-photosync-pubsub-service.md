# 2026-04-19 — feat: initial PhotoSync pubsub service

## What changed
Full initial implementation of the PhotoSync `pubsub` service: publisher (upload/list),
subscriber (poll/download/ack), background cleanup job, Alembic migrations, test suite,
CI pipeline, and Docker Compose stack.

## Key details
- `pubsub/` is a self-contained FastAPI service with its own `pyproject.toml` and `uv.lock`
- Schema is managed by Alembic; `entrypoint.sh` runs `alembic upgrade head` before uvicorn starts
- Tests use a real PostgreSQL DB (no mocks); session-scoped engine with full schema reset via Alembic before each run
- `tests/conftest.py` sets env vars before any imports to satisfy pydantic-settings eager evaluation
- `asyncio_default_fixture_loop_scope = "session"` and `asyncio_default_test_loop_scope = "session"` required in `pyproject.toml` to share the event loop between session-scoped fixtures and tests
- Auth: single bearer token (`AUTH_TOKEN` env var); `HTTPBearer` returns 403 for missing/malformed header, 401 for wrong token
- `HealthResponse.status: Literal["ok"]` and `AckResponse.status: Literal["stored"]` — narrowed from `str`

## Status
`complete`
