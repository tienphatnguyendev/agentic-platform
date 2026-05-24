import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Callable, Dict, Optional

from agentic_platform.runtime.config import RuntimeConfig, load_runtime_config


def _default_runtime_config() -> RuntimeConfig:
    return load_runtime_config()


def health_payload(config: Optional[RuntimeConfig] = None) -> Dict[str, str]:
    runtime = config or _default_runtime_config()
    return {
        "status": "ok",
        "service": "agentic-platform-api",
        "source_of_truth": runtime.source_of_truth,
        "evidence_layer": runtime.evidence_layer,
        "environment": runtime.environment.value,
        "store_backend": runtime.store_backend.value,
        "gateway_model_mode": runtime.gateway_model_mode.value,
        "policy_version": runtime.policy_version,
    }


class SimpleApp:
    def __init__(self) -> None:
        self.routes: Dict[str, Callable[[], Dict[str, str]]] = {}

    def get(self, path: str) -> Callable[[Callable[[], Dict[str, str]]], Callable[[], Dict[str, str]]]:
        def decorator(func: Callable[[], Dict[str, str]]) -> Callable[[], Dict[str, str]]:
            self.routes[path] = func
            return func

        return decorator


def create_app(force_simple: bool = False) -> Any:
    try:
        if force_simple:
            raise ModuleNotFoundError
        from fastapi import FastAPI

        app = FastAPI(title="Agentic Platform API", version="0.1.0")
    except ModuleNotFoundError:
        app = SimpleApp()

    @app.get("/health")
    def health() -> Dict[str, str]:
        return health_payload()

    return app


app = create_app()


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(health_payload()).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


def run_dev_server(host: str = "0.0.0.0", port: int = 8000) -> None:
    HTTPServer((host, port), HealthHandler).serve_forever()


if __name__ == "__main__":
    run_dev_server()
