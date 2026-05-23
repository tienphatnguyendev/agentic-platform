FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml ./
COPY platform ./platform
COPY backend ./backend
COPY frontend ./frontend
COPY configs ./configs

ENV PYTHONPATH=/app/platform:/app/backend
EXPOSE 8000

CMD ["python", "-m", "app.main"]
