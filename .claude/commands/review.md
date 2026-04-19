Review the code specified by the user. Check all three areas below and report findings grouped by area. Fix issues you find — do not just list them.

---

## 1. Duplication

- Identify logic that appears more than once and could be extracted into a shared function or Pydantic validator
- Identify response shapes that are built manually in multiple places — they should be a schema in `schemas.py`
- Identify repeated dependency wiring (`Depends(...)` in signatures) — they should be `Annotated` aliases defined once

Do not extract duplication into a helper if it would only be used once or if the abstraction would obscure intent.

---

## 2. Simplification

- Remove unnecessary intermediate variables that add no clarity
- Flatten nested conditions where the logic is equivalent
- Replace manual dict construction with a Pydantic model instantiation where a schema already exists
- Replace multi-step ORM queries with a single query where SQLAlchemy supports it
- Flag any function longer than ~30 lines that could be split at a natural boundary

Do not simplify if it makes the code harder to read or hides intent.

---

## 3. Typing

Check for these specific issues — they are all violations of this project's standards:

| Anti-pattern | Correct pattern |
|---|---|
| `dict[str, Any]` as return type | A Pydantic response model from `schemas.py` |
| `dict[str, str]` as return type | A Pydantic response model from `schemas.py` |
| `db: AsyncSession = Depends(get_db)` | `db: DB` (Annotated alias from `database.py`) |
| `Column(...)` style in models | `Mapped[T] = mapped_column(...)` style |
| `datetime.now(timezone.utc)` | `datetime.now(UTC)` |
| `str(some_uuid)` in response | Return `uuid.UUID` — Pydantic serialises it |
| `.isoformat()` in response | Return `datetime` — Pydantic serialises it |
| Missing return type on any function | Add the correct return type annotation |

After checking, run mypy to confirm no type errors were introduced:
```bash
cd pubsub && uv run mypy .
```

---

## Reporting

For each area, report:
- **Found / Nothing to fix** — one line summary
- If found: what it is, where it is (file + line), and what you changed

Then confirm: `ruff` and `mypy` both pass after your changes:
```bash
cd pubsub && uv run pre-commit run --all-files
```

---

## 4. PR review

Check if a pull request is open for the current branch:
```bash
gh pr view --json number,state 2>/dev/null
```

If a PR exists and is open, invoke the `/code-review` skill to run the full GitHub PR review on top of the local checks already done.
