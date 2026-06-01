FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

ENV PATH="/app/.venv/bin:$PATH"
ENV UV_LINK_MODE=copy

COPY pyproject.toml /app/pyproject.toml
COPY uv.lock /app/uv.lock
COPY apps /app/apps
COPY platform_sdk /app/platform_sdk
RUN pip install --no-cache-dir uv \
    && uv sync --frozen --no-dev

ENV PYTHONPATH=/app
