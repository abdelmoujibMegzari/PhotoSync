FROM python:3.12-alpine

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

RUN mkdir -p /app/uploads

COPY entrypoint.sh ./
RUN chmod +x entrypoint.sh

CMD ["uv", "run", "sh", "entrypoint.sh"]
