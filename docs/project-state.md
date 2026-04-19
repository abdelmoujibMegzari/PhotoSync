# Project State

Current snapshot of what is built, what is hardcoded, and what is planned.

---

## What is built

- **Publisher API** — upload images, list all images with per-device delivery status
- **Subscriber API** — poll pending images, download bytes, acknowledge with SHA-256 verification
- **Cleanup job** — runs hourly, deletes expired bytes from disk, marks undelivered records as `expired`
- **PostgreSQL** persistence via SQLAlchemy 2.0 async
- **Docker + Compose** — app + database, health-checked
- **Pre-commit** — ruff, mypy, conventional commits enforced on every commit
- **CI pipeline** — pre-commit checks + vulnerability scanning (pip-audit + trivy) on every PR

---

## Known limitations / hardcoded

| Item | Current state | Planned |
|------|--------------|---------|
| Authentication | Single hardcoded bearer token | Per-user tokens |
| Devices | Hardcoded list in config (`DEVICES`) | Dynamic registration via API |
| Delivery mode | Poll only (`GET /devices/{id}/pending`) | Push/webhook when device has a server |
| Users | Single user | Multi-user with per-user delivery policy |

---

## Planned features

- **Dynamic device registration** — devices register themselves with a name and optional webhook URL
- **Push delivery** — pub/sub POSTs to device webhook on upload (for always-on devices like Raspberry Pi)
- **Multi-user support** — per-user tokens, per-user device policies
- **Per-user delivery policy** — configure which devices should receive which images
