FROM ghcr.io/astral-sh/uv:0.12.17 AS uv
FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /uvx /bin/
WORKDIR /app/backend
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/backend/.venv/bin:$PATH"

COPY backend/pyproject.toml backend/uv.lock backend/README.md ./
COPY backend/src ./src
RUN uv sync --locked --no-dev

COPY backend/scripts ./scripts
COPY data/documents /app/data/documents
EXPOSE 8000
CMD ["uvicorn", "investiq.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
