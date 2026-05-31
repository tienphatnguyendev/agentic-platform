from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeRunService:
    def create_run(
        self,
        prototype_name: str,
        actor_id: str,
        session_id: str | None,
        prototype_version_id: str | None,
    ):
        assert prototype_name == "support_agent"
        assert actor_id == "local_builder"
        assert session_id is None
        assert prototype_version_id is None
        return {
            "prototype_run_id": "run_123",
            "trace_id": "trace_123",
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "session_id": "session_123",
            "model_alias": "support.fast",
            "status": "created",
        }

    def execute_message(self, run_id: str, message: str):
        assert run_id == "run_123"
        assert message == "Need help with billing"
        return {
            "prototype_run_id": "run_123",
            "message_id": "message_123",
            "assistant_message": "Support response",
            "model_call_id": "model_call_123",
            "status": "succeeded",
        }

    def read_run(self, run_id: str):
        assert run_id == "run_123"
        return {
            "prototype_run_id": "run_123",
            "trace_id": "trace_123",
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "session_id": "session_123",
            "model_alias": "support.fast",
            "status": "succeeded",
            "messages": [
                {
                    "message_id": "message_user_123",
                    "role": "user",
                    "content_redacted": "Need help with billing",
                    "status": "succeeded",
                },
                {
                    "message_id": "message_123",
                    "role": "assistant",
                    "content_redacted": "Support response",
                    "status": "succeeded",
                },
            ],
            "model_calls": [
                {
                    "model_call_id": "model_call_123",
                    "status": "attempted",
                    "model_alias": "support.fast",
                }
            ],
            "audit_event_ids": ["audit_123"],
        }


def test_create_run_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).post(
            "/runs",
            json={"prototype_name": "support_agent", "actor_id": "local_builder"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["prototype_run_id"] == "run_123"
    assert response.json()["trace_id"] == "trace_123"
    assert response.json()["prototype_version_id"] == "version_123"
    assert response.json()["session_id"] == "session_123"
    assert response.json()["model_alias"] == "support.fast"
    assert response.json()["status"] == "created"


def test_execute_message_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).post(
            "/runs/run_123/messages",
            json={"message": "Need help with billing"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "prototype_run_id": "run_123",
        "message_id": "message_123",
        "assistant_message": "Support response",
        "model_call_id": "model_call_123",
        "status": "succeeded",
    }


def test_read_run_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).get("/runs/run_123")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["prototype_run_id"] == "run_123"
    assert body["messages"][1]["content_redacted"] == "Support response"
    assert body["model_calls"][0]["model_call_id"] == "model_call_123"
    assert body["audit_event_ids"] == ["audit_123"]


def test_execute_message_rejects_blank_message() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).post("/runs/run_123/messages", json={"message": ""})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
