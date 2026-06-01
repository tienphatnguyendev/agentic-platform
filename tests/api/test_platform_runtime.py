from __future__ import annotations

import asyncio
from typing import Any

import pytest

from apps.api.services.platform_runtime import PlatformRuntimeAdapter
from platform_sdk import PlatformDeps
from platform_sdk.errors import PlatformError


def _deps(**overrides: object) -> PlatformDeps:
    values = {
        "prototype_run_id": "run_123",
        "trace_id": "trace_123",
        "prototype_namespace": "support.local.support_agent",
        "prototype_version_id": "version_123",
        "environment": "dev",
        "actor_id": "local_builder",
        "session_id": "session_123",
        "model_alias": "support.fast",
        "permission_snapshot_id": "perm_123",
        "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
    }
    values.update(overrides)
    return PlatformDeps(**values)


class FakeStore:
    def __init__(
        self,
        *,
        fail_service_action_insert: bool = False,
        fail_kb_search: bool = False,
    ) -> None:
        self.tool_calls: list[dict[str, Any]] = []
        self.service_actions: list[dict[str, Any]] = []
        self.audit_events: list[dict[str, Any]] = []
        self.feedback_events: list[dict[str, Any]] = []
        self.fail_service_action_insert = fail_service_action_insert
        self.fail_kb_search = fail_kb_search
        self.permissions = {("support_agent", "local_builder", "chat")}
        self.identities = {
            "local_builder": {
                "actor_id": "local_builder",
                "display_name": "Local Builder",
                "role": "builder",
            }
        }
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
            ("version_123", "slack", "notify"): {
                "prototype_name": "support_agent",
                "tool_name": "slack.notify",
                "tool_kind": "service",
                "tool_mode": "local_custom_event",
                "connector_name": "slack",
                "connector_action": "notify",
            },
        }
        self.kb_rows = [
            {
                "document_id": "doc_1",
                "title": "Refund policy",
                "body": "Refunds are available within 30 days for token sk-nested.",
                "metadata": {"authorization": "Bearer abc123", "notes": ["password sk-list"]},
            }
        ]
        self.messages = {("run_123", "message_123")}

    def active_prototype_by_namespace(self, namespace: str) -> dict[str, str]:
        return {"name": "support_agent", "namespace": namespace}

    def actor_by_id(self, actor_id: str) -> dict[str, str] | None:
        return self.identities.get(actor_id)

    def actor_has_permission(self, prototype_name: str, actor_id: str, permission: str) -> bool:
        return (prototype_name, actor_id, permission) in self.permissions

    def declared_tool(
        self,
        prototype_version_id: str,
        connector_name: str,
        connector_action: str,
    ) -> dict[str, Any] | None:
        return self.declared_tools.get((prototype_version_id, connector_name, connector_action))

    def insert_tool_call(self, row: dict[str, Any]) -> str:
        tool_call_id = f"tool_call_{len(self.tool_calls) + 1}"
        self.tool_calls.append({"tool_call_id": tool_call_id, **row})
        return tool_call_id

    def update_tool_call_status(
        self,
        tool_call_id: str,
        status: str,
        error_code: str | None,
        output_snapshot: dict[str, Any],
    ) -> None:
        row = next(item for item in self.tool_calls if item["tool_call_id"] == tool_call_id)
        row["status"] = status
        row["error_code"] = error_code
        row["output_snapshot"] = output_snapshot

    def insert_service_action(self, row: dict[str, Any]) -> str:
        if self.fail_service_action_insert:
            raise RuntimeError("database sk-service-action failed")
        service_action_id = f"service_action_{len(self.service_actions) + 1}"
        self.service_actions.append({"service_action_id": service_action_id, **row})
        return service_action_id

    def insert_feedback_event(self, row: dict[str, Any]) -> str:
        feedback_event_id = f"feedback_{len(self.feedback_events) + 1}"
        self.feedback_events.append({"feedback_event_id": feedback_event_id, **row})
        return feedback_event_id

    def insert_audit_event(self, row: dict[str, Any]) -> str:
        audit_event_id = f"audit_{len(self.audit_events) + 1}"
        self.audit_events.append({"audit_event_id": audit_event_id, **row})
        return audit_event_id

    def message_belongs_to_run(self, run_id: str, message_id: str) -> bool:
        return (run_id, message_id) in self.messages

    def search_support_kb(self, query: str, limit: int) -> list[dict[str, Any]]:
        if self.fail_kb_search:
            raise RuntimeError("support-kb sk-search failed")
        return self.kb_rows[:limit]


def test_current_user_returns_redacted_actor() -> None:
    runtime = PlatformRuntimeAdapter(FakeStore())

    user = runtime.current_user(_deps())

    assert user.actor_id == "local_builder"
    assert user.display_name == "Local Builder"
    assert user.role == "builder"


def test_support_kb_search_records_tool_call() -> None:
    async def run() -> list[dict[str, object]]:
        async with runtime.database("support-kb", _deps()) as db:
            return await db.vector_search("refund sk-secret", limit=9)

    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    result = asyncio.run(run())

    assert result == [
        {
            "document_id": "doc_1",
            "title": "Refund policy",
            "body": "Refunds are available within 30 days for token sk-nested.",
            "metadata": {"authorization": "Bearer abc123", "notes": ["password sk-list"]},
        }
    ]
    assert store.tool_calls[0]["tool_name"] == "support-kb.search"
    assert store.tool_calls[0]["status"] == "succeeded"
    assert store.tool_calls[0]["input_snapshot"]["query"] == "refund [REDACTED]"
    assert store.tool_calls[0]["input_snapshot"]["limit"] == 5
    output = store.tool_calls[0]["output_snapshot"]
    assert output["results"][0]["body"] == "Refunds are available within 30 days for token [REDACTED]"
    assert output["results"][0]["metadata"]["authorization"] == "[REDACTED]"
    assert output["results"][0]["metadata"]["notes"] == ["password [REDACTED]"]
    assert store.audit_events[-1]["event_type"] == "connector.tool_call.succeeded"
    assert store.audit_events[-1]["metadata_snapshot"]["tool_call_id"] == "tool_call_1"


def test_jira_create_issue_records_proposed_action() -> None:
    async def run() -> dict[str, object]:
        async with runtime.service("jira", _deps()) as jira:
            return await jira.create_issue("billing outage sk-secret", "high")

    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    result = asyncio.run(run())

    assert result["status"] == "proposed"
    assert result["service_action_id"] == "service_action_1"
    assert store.service_actions[0]["status"] == "proposed"
    assert store.service_actions[0]["connector_mode"] == "proposed_write"
    assert store.service_actions[0]["payload_snapshot"]["issue"] == "billing outage [REDACTED]"


def test_slack_notify_records_local_event_without_service_action() -> None:
    async def run() -> dict[str, object]:
        async with runtime.service("slack", _deps()) as slack:
            return await slack.notify("#support", "billing resolved")

    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    result = asyncio.run(run())

    assert result["status"] == "recorded_local_event"
    assert store.service_actions == []
    assert store.tool_calls[0]["tool_name"] == "slack.notify"
    assert store.audit_events[-1]["event_type"] == "connector.slack.local_event"


def test_undeclared_connector_fails_closed() -> None:
    runtime = PlatformRuntimeAdapter(FakeStore())

    with pytest.raises(PlatformError) as exc:
        runtime.service("crm", _deps())

    assert exc.value.error_code == "CONFIGURATION_ERROR"


def test_jira_create_issue_marks_tool_call_failed_on_store_error() -> None:
    async def run() -> None:
        async with runtime.service("jira", _deps()) as jira:
            await jira.create_issue("billing outage", "high")

    store = FakeStore(fail_service_action_insert=True)
    runtime = PlatformRuntimeAdapter(store)

    with pytest.raises(PlatformError) as exc:
        asyncio.run(run())

    assert exc.value.error_code == "CONNECTOR_ERROR"
    assert exc.value.prototype_run_id == "run_123"
    assert exc.value.trace_id == "trace_123"
    assert store.tool_calls[0]["status"] == "failed"
    assert store.tool_calls[0]["error_code"] == "CONNECTOR_ERROR"
    assert store.tool_calls[0]["output_snapshot"]["error"] == "database [REDACTED] failed"


def test_support_kb_search_failure_uses_structured_connector_error() -> None:
    async def run() -> None:
        async with runtime.database("support-kb", _deps()) as db:
            await db.vector_search("refund")

    store = FakeStore(fail_kb_search=True)
    runtime = PlatformRuntimeAdapter(store)

    with pytest.raises(PlatformError) as exc:
        asyncio.run(run())

    assert exc.value.error_code == "CONNECTOR_ERROR"
    assert exc.value.audit_event_id == "audit_1"
    assert store.tool_calls[0]["status"] == "failed"
    assert store.audit_events[0]["event_type"] == "connector.failed"


def test_declared_tool_mode_mismatch_is_audited() -> None:
    store = FakeStore()
    store.declared_tools[("version_123", "jira", "create_ticket")]["tool_mode"] = "read"
    runtime = PlatformRuntimeAdapter(store)

    with pytest.raises(PlatformError) as exc:
        runtime.check_declared_tool(_deps(), "jira", "create_ticket", "service", "proposed_write")

    assert exc.value.error_code == "POLICY_DENIED"
    assert exc.value.audit_event_id == "audit_1"
    assert store.audit_events[0]["event_type"] == "connector.policy_denied"


def test_record_feedback_validates_message_belongs_to_run() -> None:
    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    with pytest.raises(PlatformError) as exc:
        runtime.record_feedback(
            {"rating": "thumbs_up", "message_id": "foreign_message"},
            deps=_deps(),
        )

    assert exc.value.error_code == "POLICY_DENIED"
    assert exc.value.prototype_run_id == "run_123"
    assert exc.value.audit_event_id == "audit_1"
    assert store.feedback_events == []


def test_record_feedback_invalid_rating_preserves_run_context() -> None:
    runtime = PlatformRuntimeAdapter(FakeStore())

    with pytest.raises(PlatformError) as exc:
        runtime.record_feedback({"rating": "stars"}, deps=_deps())

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert exc.value.prototype_run_id == "run_123"
    assert exc.value.trace_id == "trace_123"


def test_record_feedback_rejects_non_string_message_id() -> None:
    runtime = PlatformRuntimeAdapter(FakeStore())

    with pytest.raises(PlatformError) as exc:
        runtime.record_feedback({"rating": "thumbs_up", "message_id": 123}, deps=_deps())

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert exc.value.prototype_run_id == "run_123"
