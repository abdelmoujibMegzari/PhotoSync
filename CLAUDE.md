# Claude Instructions for PhotoSync

## Project layout
- Git repo root is `PhotoSync/`. Services live in subfolders (e.g. `pubsub/`).
- Each service has its own `pyproject.toml`, `uv.lock`, `.python-version`, and `Dockerfile`.
- `docker-compose.yml` lives at the repo root and wires services together.
- `.pre-commit-config.yaml` lives at the repo root (pre-commit is always tied to the git root).

## Dependency management
- Always use `pyproject.toml` + `uv`. Never use `requirements.txt`.
- Pin Python with both `requires-python` in `[project]` (package constraint) and a `.python-version` file inside the service folder (exact interpreter for venv). Note: `python-version` is not a valid `[tool.uv]` key.
- Dev dependencies go in `[dependency-groups] dev`, not `[tool.uv] dev-dependencies` (deprecated).
- Run uv with its full path (`/Users/abdelmoujibmegzari/.local/bin/uv`) in Bash tool calls — do not `export PATH`.
- Use `uv sync --dev` to install all dependencies including dev.

## Docker
- Base image: `python:3.12-alpine` (fewer CVEs than `-slim`).
- Copy `uv` binary from `ghcr.io/astral-sh/uv:latest` and use `uv sync --frozen --no-dev` to install deps.
- Use `uv run` as the container entrypoint.
- Use `healthcheck` on the database service and `depends_on: condition: service_healthy` on app services.

## FastAPI patterns
- Use `Annotated` type aliases for all repeated dependencies. Define them next to the dependency function:
  ```python
  DB = Annotated[AsyncSession, Depends(get_db)]
  ```
  Then use `db: DB` in route signatures — never `db: AsyncSession = Depends(get_db)`.
- Always annotate route functions with proper return types — never `dict[str, Any]`.
- Use Pydantic response models (in `schemas.py`) instead of raw dicts for all route return types.
- Use `model_config = ConfigDict(from_attributes=True)` on response models that are built from ORM objects.
- Use `@classmethod def from_<model>(cls, ...)` on response models when a computed field (e.g. `bytes_available`) can't be read directly from ORM attributes.

## SQLAlchemy
- Use SQLAlchemy 2.0 `Mapped` + `mapped_column()` style. Never use the legacy `Column()` style.
  ```python
  id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
  bytes_path: Mapped[str | None] = mapped_column(Text, nullable=True)
  ```
- Use `AsyncSession` and `create_async_engine` with `asyncpg` as the driver.
- Always use PostgreSQL — never SQLite.

## Type annotations
- Always annotate generator functions with `AsyncGenerator[YieldType, None]`:
  ```python
  async def get_db() -> AsyncGenerator[AsyncSession, None]:
  ```
- Use `datetime.now(UTC)` (Python 3.11+) — not `datetime.now(timezone.utc)`.
- Return types on every function, including FastAPI route handlers.

## Code quality
- Pre-commit hooks on every project: `pre-commit-hooks` (trailing whitespace, end-of-file, check-yaml, check-merge-conflict), `ruff` (lint + fix), `ruff-format`, `mypy`.
- Mypy config: `strict = true`, `ignore_missing_imports = true`, `plugins = ["pydantic.mypy"]`.
- Ruff config: `line-length = 100`, `target-version = "py312"`, `select = ["E", "F", "I", "UP"]`.
- Always add to `.gitignore`: `.mypy_cache/`, `.ruff_cache/`, `.venv/`, `__pycache__/`, `uploads/`, `.env`.
- Run `pre-commit run --all-files` after any batch of changes and fix all failures before committing.

## General
- Use `UUID` path parameters typed as `uuid.UUID` in route signatures (FastAPI validates and parses automatically).
- `BYTES_TTL_DAYS` and other tuneable values come from env vars via `pydantic-settings`.
- Hardcoded values (single user token, device list) are noted with a comment marking them as future dynamic config.
