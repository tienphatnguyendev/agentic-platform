from fastapi.testclient import TestClient

from apps.api.main import app


def test_health_and_ready_endpoints(monkeypatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "http://localhost:54321")
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)

    client = TestClient(app)

    assert client.get("/health").json() == {"status": "ok", "service": "platform-api"}
    ready = client.get("/ready").json()

    assert ready["status"] == "ready"
    assert ready["dependencies"]["supabase"] == "configured"
    assert ready["dependencies"]["litellm"] == "configured"
    assert ready["dependencies"]["mlflow"] == "missing"


def test_public_config_redacts_secret_environment(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-live-secret")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-secret")
    monkeypatch.setenv("LITELLM_MASTER_KEY", "master-secret")

    client = TestClient(app)
    body = client.get("/config/public").json()
    rendered = repr(body)

    assert body["environment"] == "dev"
    assert "sk-live-secret" not in rendered
    assert "service-secret" not in rendered
    assert "master-secret" not in rendered
