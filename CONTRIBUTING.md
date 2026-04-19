# Contributing

## Local development

```bash
cd pubsub
uv sync --dev
uv run --directory pubsub pre-commit install --hook-type pre-commit --hook-type commit-msg
```

Run linting and type checks:

```bash
uv run pre-commit run --all-files
```

## GitHub Actions secrets

The CI pipeline requires these secrets set in the repository settings (`Settings → Secrets and variables → Actions`):

| Secret | Description |
|--------|-------------|
| `TEST_DB_PASSWORD` | Password for the ephemeral PostgreSQL test database |
| `TEST_AUTH_TOKEN` | Bearer token used by tests to authenticate against the API |

## Commit format

This project uses [Conventional Commits](https://www.conventionalcommits.org/). The format is enforced by a `commit-msg` hook.

```
type(optional-scope): description
```

| Type | When to use |
|------|-------------|
| `feat` | New feature |
| `fix` | Bug fix |
| `chore` | Maintenance, dependency updates |
| `docs` | Documentation only |
| `refactor` | Code change that is not a fix or feature |
| `test` | Adding or updating tests |
| `ci` | CI/CD changes |
| `build` | Build system or Docker changes |
| `perf` | Performance improvement |

**Examples:**

```
feat: add device registration endpoint
fix(cleanup): handle null bytes_path
chore: update dependencies
ci: add vulnerability scanning job
```
