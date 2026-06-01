from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

import apps.api.main as api_main
from apps.api.services.runs import RunService
from platform_sdk import current_user, get_database, get_service, record_feedback
from platform_sdk.errors import PlatformError


class MessageStore:
    def __init__(self) -> None:
        self.run = {
            "prototype_run_id": "run_123",
            "trace_id": "trace_123",
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "session_id": "session_123",
            "environment": "dev",
            "model_alias": "support.fast",
            "route_id": "route_123",
            "status": "created",
            "error_code": None,
            "mlflow_run_id": None,
            "mlflow_trace_id": None,
        }
        self.messages: list[dict[str, object]] = []
        self.model_calls: list[dict[str, object]] = []
        self.tool_calls = [
            {
                "tool_call_id": "tool_call_123",
                "connector_name": "support-kb",
                "connector_action": "search",
                "tool_name": "support-kb.search",
                "status": "succeeded",
            }
        ]
        self.service_actions = [
            {
                "service_action_id": "service_action_123",
                "connector_name": "jira",
                "connector_action": "create_ticket",
                "status": "proposed",
            }
        ]
        self.service_action_decisions = []
        self.feedback_events = [
            {
                "feedback_event_id": "feedback_123",
                "rating": "thumbs_up",
                "is_eval_candidate": True,
            }
        ]
        self.audit_events: list[dict[str, object]] = []
        self.declared_tools = {
            ("version_123", "support-kb", "search"): {
                "prototype_name": "support_agent",
                "tool_name": "support-kb.search",
                "tool_kind": "database",
                "tool_mode": "read",
                "connector_name": "support-kb",
                "connector_action": "search",
            },
            ("version_123", "jira", "create_ticket"): {
                "prototype_name": "support_agent",
                "tool_name": "jira.create_ticket",
                "tool_kind": "service",
                "tool_mode": "proposed_write",
                "connector_name": "jira",
                "connector_action": "create_ticket",
            },
        }
        self.kb_rows = [
            {
                "document_id": "support_kb_refunds",
                "title": "Refund policy",
                "body": "Refunds are available within 30 days.",
                "tags": ["refunds"],
            }
        ]

    def run_by_id(self, run_id: str):
        assert run_id == "run_123"
        return self.run

    def active_prototype_by_namespace(self, namespace: str):
        assert namespace == "support.local.support_agent"
        return {"name": "support_agent", "namespace": namespace}

    def actor_by_id(self, actor_id: str):
        if actor_id == "local_builder":
            return {
                "actor_id": "local_builder",
                "display_name": "Local Builder",
                "role": "builder",
            }
        return None

    def actor_has_permission(self, prototype_name: str, actor_id: str, permission: str) -> bool:
        return (prototype_name, actor_id, permission) == ("support_agent", "local_builder", "chat")

    def declared_tool(self, prototype_version_id: str, connector_name: str, connector_action: str):
        return self.declared_tools.get((prototype_version_id, connector_name, connector_action))

    def route_for_version(self, version_id: str):
        assert version_id == "version_123"
        return {
            "route_id": "route_123",
            "model_alias": "support.fast",
            "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
        }

    def update_run_status(self, run_id: str, status: str, error_code: str | None = None) -> None:
        assert run_id == "run_123"
        self.run["status"] = status
        self.run["error_code"] = error_code

    def insert_message(self, message: dict[str, object]) -> str:
        message_id = f"message_{len(self.messages) + 1}"
        self.messages.append({"message_id": message_id, **message})
        return message_id

    def insert_model_call(self, model_call: dict[str, object]) -> str:
        model_call_id = "model_call_123"
        self.model_calls.append({"model_call_id": model_call_id, **model_call})
        return model_call_id

    def update_model_call_status(self, model_call_id: str, status: str, error_code: str | None = None) -> None:
        assert model_call_id == "model_call_123"
        self.model_calls[0]["status"] = status
        self.model_calls[0]["error_code"] = error_code

    def insert_audit_event(self, event: dict[str, object]) -> str:
        audit_event_id = f"audit_{len(self.audit_events) + 1}"
        self.audit_events.append({"audit_event_id": audit_event_id, **event})
        return audit_event_id

    def insert_tool_call(self, row: dict[str, object]) -> str:
        tool_call_id = f"tool_call_{len(self.tool_calls) + 1}"
        self.tool_calls.append({"tool_call_id": tool_call_id, **row})
        return tool_call_id

    def update_tool_call_status(
        self,
        tool_call_id: str,
        status: str,
        error_code: str | None,
        output_snapshot: dict[str, object],
    ) -> None:
        row = next(item for item in self.tool_calls if item["tool_call_id"] == tool_call_id)
        row["status"] = status
        row["error_code"] = error_code
        row["output_snapshot"] = output_snapshot

    def insert_service_action(self, row: dict[str, object]) -> str:
        service_action_id = f"service_action_{len(self.service_actions) + 1}"
        self.service_actions.append({"service_action_id": service_action_id, **row})
        return service_action_id

    def insert_feedback_event(self, row: dict[str, object]) -> str:
        feedback_event_id = f"feedback_{len(self.feedback_events) + 1}"
        self.feedback_events.append({"feedback_event_id": feedback_event_id, **row})
        return feedback_event_id

    def search_support_kb(self, query: str, limit: int):
        return self.kb_rows[:limit]

    def message_belongs_to_run(self, run_id: str, message_id: str) -> bool:
        return any(
            message["prototype_run_id"] == run_id and message["message_id"] == message_id
            for message in self.messages
        )

    def messages_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.messages

    def model_calls_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.model_calls

    def tool_calls_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.tool_calls

    def service_actions_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.service_actions

    def service_action_decisions_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.service_action_decisions

    def feedback_events_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.feedback_events

    def audit_events_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.audit_events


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
            "tool_calls": [
                {
                    "tool_call_id": "tool_call_123",
                    "connector_name": "support-kb",
                    "connector_action": "search",
                    "tool_name": "support-kb.search",
                    "status": "succeeded",
                }
            ],
            "service_actions": [
                {
                    "service_action_id": "service_action_123",
                    "connector_name": "jira",
                    "connector_action": "create_ticket",
                    "status": "proposed",
                }
            ],
            "service_action_decisions": [],
            "feedback_events": [
                {
                    "feedback_event_id": "feedback_123",
                    "rating": "thumbs_up",
                    "is_eval_candidate": True,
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
    assert body["tool_calls"][0]["tool_call_id"] == "tool_call_123"
    assert body["service_actions"][0]["service_action_id"] == "service_action_123"
    assert body["service_action_decisions"] == []
    assert body["feedback_events"][0]["feedback_event_id"] == "feedback_123"
    assert body["audit_event_ids"] == ["audit_123"]


def test_read_run_includes_tools_actions_and_feedback() -> None:
    store = MessageStore()
    service = RunService(store=store, prototypes_root=Path("prototypes"))  # type: ignore[arg-type]

    read_model = service.read_run("run_123")

    assert read_model["tool_calls"][0]["tool_call_id"] == "tool_call_123"  # type: ignore[index]
    assert read_model["service_actions"][0]["service_action_id"] == "service_action_123"  # type: ignore[index]
    assert read_model["service_action_decisions"] == []
    assert read_model["feedback_events"][0]["feedback_event_id"] == "feedback_123"  # type: ignore[index]
    store.audit_events.append(
        {
            "audit_event_id": "audit_123",
            "event_type": "connector.tool_call.succeeded",
            "status": "succeeded",
        }
    )
    read_model = service.read_run("run_123")
    assert read_model["audit_event_ids"] == ["audit_123"]
    assert read_model["audit_events"][0]["event_type"] == "connector.tool_call.succeeded"  # type: ignore[index]


def test_execute_message_rejects_blank_message() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).post("/runs/run_123/messages", json={"message": ""})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


def test_execute_message_persists_and_returns_redacted_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_entrypoint(message: str, deps) -> str:
        return f"assistant saw {message} and sk-assistant-secret"

    monkeypatch.setattr("apps.api.services.runs.load_runtime_entrypoint", lambda root: fake_entrypoint)
    store = MessageStore()
    service = RunService(store=store, prototypes_root=Path("prototypes"))  # type: ignore[arg-type]

    result = asyncio.run(service.execute_message("run_123", "user sent sk-user-secret"))
    read_model = service.read_run("run_123")
    serialized = repr(read_model)

    assert result["assistant_message"] == "assistant saw user sent [REDACTED] and [REDACTED]"
    assert "[REDACTED]" in serialized
    assert "sk-user-secret" not in serialized
    assert "sk-assistant-secret" not in serialized


def test_execute_message_installs_runtime_adapter_for_sdk_helpers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_entrypoint(message: str, deps) -> str:
        user = current_user()
        async with get_database("support-kb", ctx=deps) as db:
            results = await db.vector_search("refund sk-query-secret", limit=2)
        async with get_service("jira", ctx=deps) as jira:
            action = await jira.create_issue("billing sk-ticket-secret", "high")
        feedback = record_feedback({"rating": "thumbs_up", "comment": "useful sk-feedback"}, ctx=deps)
        return f"{user.actor_id}:{results[0]['title']}:{action['status']}:{feedback['rating']}"

    monkeypatch.setattr("apps.api.services.runs.load_runtime_entrypoint", lambda root: fake_entrypoint)
    store = MessageStore()
    service = RunService(store=store, prototypes_root=Path("prototypes"))  # type: ignore[arg-type]

    result = asyncio.run(service.execute_message("run_123", "Need a refund"))

    assert result["assistant_message"] == "local_builder:Refund policy:proposed:thumbs_up"
    assert store.tool_calls[-2]["tool_name"] == "support-kb.search"
    assert store.tool_calls[-2]["status"] == "succeeded"
    assert store.tool_calls[-1]["tool_name"] == "jira.create_ticket"
    assert store.service_actions[-1]["status"] == "proposed"
    assert store.service_actions[-1]["payload_snapshot"]["issue"] == "billing [REDACTED]"
    assert store.feedback_events[-1]["rating"] == "thumbs_up"
    assert store.feedback_events[-1]["comment_redacted"] == "useful [REDACTED]"


def test_execute_message_deactivates_runtime_for_background_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    background: dict[str, object] = {}

    async def fake_entrypoint(message: str, deps) -> str:
        release = asyncio.Event()
        observed: dict[str, object] = {}

        async def late_sdk_call() -> None:
            await release.wait()
            try:
                current_user()
            except PlatformError as exc:
                observed["error_code"] = exc.error_code
                observed["prototype_run_id"] = exc.prototype_run_id
            else:
                observed["error_code"] = "NO_ERROR"

        background["release"] = release
        background["observed"] = observed
        background["task"] = asyncio.create_task(late_sdk_call())
        return "done"

    async def run_scenario() -> dict[str, object]:
        result = await service.execute_message("run_123", "Need help")
        release = background["release"]
        assert isinstance(release, asyncio.Event)
        release.set()
        task = background["task"]
        assert isinstance(task, asyncio.Task)
        await task
        return result

    monkeypatch.setattr("apps.api.services.runs.load_runtime_entrypoint", lambda root: fake_entrypoint)
    store = MessageStore()
    service = RunService(store=store, prototypes_root=Path("prototypes"))  # type: ignore[arg-type]

    result = asyncio.run(run_scenario())

    assert result["status"] == "succeeded"
    observed = background["observed"]
    assert isinstance(observed, dict)
    assert observed["error_code"] == "CONFIGURATION_ERROR"
    assert observed["prototype_run_id"] == "run_123"


def test_execute_message_deactivates_precreated_connector_coroutines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    background: dict[str, object] = {}

    async def fake_entrypoint(message: str, deps) -> str:
        async with get_database("support-kb", ctx=deps) as db:
            background["search"] = db.vector_search("refund", limit=1)
        return "done"

    async def run_scenario() -> dict[str, object]:
        result = await service.execute_message("run_123", "Need help")
        search = background["search"]
        try:
            await search  # type: ignore[misc]
        except PlatformError as exc:
            background["error_code"] = exc.error_code
            background["prototype_run_id"] = exc.prototype_run_id
        else:
            background["error_code"] = "NO_ERROR"
        return result

    monkeypatch.setattr("apps.api.services.runs.load_runtime_entrypoint", lambda root: fake_entrypoint)
    store = MessageStore()
    service = RunService(store=store, prototypes_root=Path("prototypes"))  # type: ignore[arg-type]

    result = asyncio.run(run_scenario())

    assert result["status"] == "succeeded"
    assert background["error_code"] == "CONFIGURATION_ERROR"
    assert background["prototype_run_id"] == "run_123"
    assert [call["tool_call_id"] for call in store.tool_calls] == ["tool_call_123"]
