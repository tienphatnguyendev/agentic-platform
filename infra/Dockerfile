FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml ./
COPY uv.lock ./
COPY platform ./platform
COPY backend ./backend
COPY frontend ./frontend
COPY configs ./configs
RUN python -m pip install --no-cache-dir "fastapi>=0.110" "streamlit>=1.35" "mlflow>=2.12" "supabase>=2.4"

ENV PYTHONPATH=/app/platform:/app/backend
EXPOSE 8000

CMD ["python", "-m", "app.main"]
