Write tests for the code specified by the user. Follow these rules exactly.

---

## 0. Before writing anything

Read the code under test. Understand:
- What the function/endpoint actually does
- What can go wrong (invalid input, missing state, expired data, auth failures)
- What external systems it touches (DB, filesystem, external services)

Run the existing test suite first to see the current state:
```bash
cd pubsub && uv run pytest --tb=short
```

---

## 1. Decide: unit or integration

**Unit test** when:
- The logic can be exercised without a real database or filesystem
- The behaviour under test is a decision (e.g. branch, calculation, validation rule)
- You can inject fakes/stubs at clear boundaries without fighting the code

**Integration test** when:
- The behaviour only makes sense end-to-end (e.g. upload → poll → download → ack)
- You are testing that the API returns the correct HTTP status and response shape
- You are testing persistence (data survives a round-trip through the DB)

Use `tests/unit/` and `tests/integration/` subfolders. Create `__init__.py` in each.

---

## 2. What to test — and what NOT to test

### Test this
- **Real scenarios**: a device polls and gets only its own pending images; a second ack after the first is a no-op or error
- **Edge cases**: image already expired when device polls; SHA-256 mismatch on ack; unknown device ID; file deleted from disk but record still in DB
- **Auth**: every endpoint rejects requests with a missing or wrong token
- **Business rules**: bytes_path becomes null after expiry; status transitions (pending → stored, pending → expired)

### Never test this
- That Pydantic rejects a missing field — that is testing Pydantic, not your code
- That SQLAlchemy executes a query — that is testing SQLAlchemy
- That a mock returns what you configured it to return — that tests nothing
- The happy path only — if you write one test per endpoint and all pass, the suite is not useful

---

## 3. Writing the tests

### Integration tests
Use the `client` fixture from `conftest.py` (httpx `AsyncClient` with the FastAPI app).
Override dependencies to inject a test database session — do not hit the real database.

```python
# Pattern for DB override in integration tests
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from database import get_db, Base

TEST_DATABASE_URL = "postgresql+asyncpg://..."

@pytest.fixture
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine)
    async with session_factory() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
```

### Unit tests
Instantiate the classes or call the functions directly. Use `unittest.mock` or plain fakes — but only to isolate the unit under test, not as the subject of assertions.

### Naming
```
test_<what>_<condition>_<expected outcome>
# examples:
test_ack_sha256_mismatch_returns_400
test_download_expired_image_returns_410
test_pending_only_returns_images_for_requesting_device
```

---

## 4. Coverage check

After writing tests, run:
```bash
cd pubsub && uv run pytest --tb=short
```

Check the coverage report. For every new file or function introduced in the same PR:
- Coverage must be ≥ 80%
- If it is below 80%, identify which branches are untested and add tests for them
- Do not add tests purely to hit the number — only add them if they test a real scenario

If a line is genuinely untestable (e.g. a `except Exception` safety net), mark it:
```python
except Exception:  # pragma: no cover
    logger.exception(...)
```

---

## 5. Sanity checks before finishing

- [ ] No test asserts only on mock call counts without also checking observable behaviour
- [ ] No test imports and re-tests a third-party library's own behaviour
- [ ] Every test has a clear failure message (use `pytest.raises`, descriptive variable names)
- [ ] Tests are independent — no shared mutable state between tests
- [ ] The suite passes cleanly with `uv run pytest`
