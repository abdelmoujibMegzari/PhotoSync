.PHONY: up down test

up:
	docker compose up --build

down:
	docker compose down

test:
	docker compose up -d --wait db
	docker compose exec db psql -U photosync -c "CREATE DATABASE photosync_test" 2>/dev/null || true
	cd pubsub && uv run pytest
