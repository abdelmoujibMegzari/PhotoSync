# PhotoSync

A pub/sub service that distributes images from a user or app to one or more storage devices (laptops, Raspberry Pis). The service temporarily holds image bytes, notifies devices of pending deliveries, verifies transfers via SHA-256, and auto-deletes bytes after a configurable TTL.

## How it works

1. **Publish** — a user uploads an image via the API
2. **Poll** — storage devices periodically poll for pending images
3. **Download** — devices pull the image bytes
4. **Ack** — devices confirm successful storage with a SHA-256 hash
5. **Expire** — image bytes are deleted from the pub/sub after `BYTES_TTL_DAYS`; the metadata record (which device stored what) is kept

## Quick start

**Prerequisites:** Docker and Docker Compose

```bash
cp .env.example .env        # set AUTH_TOKEN and BYTES_TTL_DAYS
docker compose up --build
```

The API is available at `http://localhost:8000`.
Interactive docs: `http://localhost:8000/docs`

## API overview

All endpoints require `Authorization: Bearer <AUTH_TOKEN>`.

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/images` | Upload an image |
| `GET` | `/images` | List all images and their delivery status |
| `GET` | `/devices/{device_id}/pending` | Get pending images for a device |
| `GET` | `/images/{image_id}/download` | Download image bytes |
| `POST` | `/images/{image_id}/ack` | Confirm successful storage (`{ device_id, sha256 }`) |
| `GET` | `/health` | Health check |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Docs

- [Project state](docs/project-state.md) — what is built, hardcoded, and planned
- [Changelog](docs/changelog/) — one entry per commit

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | — | PostgreSQL connection string |
| `AUTH_TOKEN` | — | Bearer token for all requests |
| `BYTES_TTL_DAYS` | `7` | Days before image bytes are deleted |
| `UPLOAD_DIR` | `/app/uploads` | Where image bytes are stored |
