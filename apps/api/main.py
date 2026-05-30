from __future__ import annotations

import os

from fastapi import FastAPI
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from starlette.responses import Response


REQUESTS = Counter("platform_api_requests_total", "Platform API requests", ["endpoint"])

app = FastAPI(title="Agentic Platform API", version="0.1.0")


def _configured(value: str | None) -> str:
    return "configured" if value else "missing"


@app.get("/health")
def health() -> dict[str, str]:
    REQUESTS.labels(endpoint="/health").inc()
    return {"status": "ok", "service": "platform-api"}


@app.get("/ready")
def ready() -> dict[str, object]:
    REQUESTS.labels(endpoint="/ready").inc()
    return {
        "status": "ready",
        "dependencies": {
            "supabase": _configured(os.getenv("SUPABASE_URL")),
            "litellm": _configured(os.getenv("LITELLM_PROXY_URL")),
            "mlflow": _configured(os.getenv("MLFLOW_TRACKING_URI")),
        },
    }


@app.get("/config/public")
def public_config() -> dict[str, object]:
    REQUESTS.labels(endpoint="/config/public").inc()
    return {
        "environment": os.getenv("AGENTIC_ENVIRONMENT", "dev"),
        "local_urls": {
            "api": os.getenv("PLATFORM_API_URL", "http://localhost:8000"),
            "litellm": os.getenv("LITELLM_PROXY_URL", "http://localhost:4000"),
            "mlflow": os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"),
            "prometheus": os.getenv("PROMETHEUS_URL", "http://localhost:9090"),
            "grafana": os.getenv("GRAFANA_URL", "http://localhost:3000"),
        },
        "seeded": {
            "model_aliases": ["support.fast", "support.cheap", "analysis.strong"],
            "identities": ["local_builder", "local_reviewer", "local_readonly"],
            "connectors": ["prototype-store", "support-kb", "jira", "slack"],
        },
    }


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
