from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "compose.yaml"
COMPOSE_PROJECT = "agentic-platform-local"
SUPABASE_WORKDIR = REPO_ROOT / "services" / "supabase"
ENV_EXAMPLE_FILE = REPO_ROOT / ".env.example"
ENV_FILE = REPO_ROOT / ".env"


@dataclass(frozen=True)
class PortRequirement:
    service: str
    host: str
    port: int


REQUIRED_PORTS: tuple[PortRequirement, ...] = (
    PortRequirement("litellm", "127.0.0.1", 4000),
    PortRequirement("mlflow", "127.0.0.1", 5000),
    PortRequirement("prometheus", "127.0.0.1", 9090),
    PortRequirement("grafana", "127.0.0.1", 3000),
    PortRequirement("api", "127.0.0.1", 8000),
    PortRequirement("streamlit", "127.0.0.1", 8501),
    PortRequirement("supabase-api", "127.0.0.1", 54321),
    PortRequirement("supabase-db", "127.0.0.1", 54322),
    PortRequirement("supabase-studio", "127.0.0.1", 54323),
    PortRequirement("supabase-inbucket", "127.0.0.1", 54324),
)


COMPOSE_SERVICES: tuple[str, ...] = (
    "litellm-postgres",
    "litellm",
    "mlflow",
    "prometheus",
    "grafana",
    "api",
    "streamlit",
)


HTTP_SERVICE_URLS: dict[str, str] = {
    "litellm": "http://127.0.0.1:4000/health",
    "mlflow": "http://127.0.0.1:5000",
    "prometheus": "http://127.0.0.1:9090/-/ready",
    "grafana": "http://127.0.0.1:3000/api/health",
    "api": "http://127.0.0.1:8000/health",
    "streamlit": "http://127.0.0.1:8501",
}
