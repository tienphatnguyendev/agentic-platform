from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

import apps.api.main as api_main
from apps.api.services.actions import ActionDecisionService
from apps.api.services.feedback import FeedbackService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


class FakeActionDecisionService:
    def decide(
        self,
        action_id: str,
        reviewer_actor_id: str,
        decision: str,
        reason: str | None,
    ) -> dict[str, object]:
        assert action_id == "service_action_123"
        assert reviewer_actor_id == "local_reviewer"
        assert decision == "confirm_local_only"
        assert reason == "looks safe"
        return {
            "service_action_id": "service_action_123",
            "service_action_decision_id": "decision_123",
            "status": "confirmed_local_only",
            "decision": "confirm_local_only",
            "audit_event_id": "audit_123",
        }


class FakeFeedbackService:
    def record_feedback(
        self,
        run_id: str,
        actor_id: str,
        message_id: str | None,
        rating: str,
        comment: str | None,
        is_eval_candidate: bool,
    ) -> dict[str, object]:
        assert run_id == "run_123"
        assert actor_id == "local_builder"
        assert message_id == "message_123"
        assert rating == "thumbs_up"
        assert comment == "helpful"
        assert is_eval_candidate is False
        return {
            "feedback_event_id": "feedback_123",
            "prototype_run_id": "run_123",
            "message_id": "message_123",
            "rating": "thumbs_up",
            "is_eval_candidate": False,
            "audit_event_id": "audit_feedback",
        }

    def mark_eval_candidate(
        self,
        run_id: str,
        actor_id: str,
        message_id: str | None,
        feedback_event_id: str | None,
        reason: str | None,
    ) -> dict[str, object]:
        assert run_id == "run_123"
        assert actor_id == "local_builder"
        assert message_id is None
        assert feedback_event_id == "feedback_123"
        assert reason == "great regression case"
        return {
            "feedback_event_id": "feedback_123",
            "is_eval_candidate": True,
            "audit_event_id": "audit_eval_candidate",
        }


def test_action_decision_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.action_decision_service] = lambda: FakeActionDecisionService()
    try:
        response = TestClient(app).post(
            "/service-actions/service_action_123/decisions",
            json={
                "reviewer_actor_id": "local_reviewer",
                "decision": "confirm_local_only",
                "reason": "looks safe",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed_local_only"
    assert response.json()["audit_event_id"] == "audit_123"


def test_feedback_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.feedback_service] = lambda: FakeFeedbackService()
    try:
        response = TestClient(app).post(
            "/runs/run_123/feedback",
            json={
                "actor_id": "local_builder",
                "message_id": "message_123",
                "rating": "thumbs_up",
                "comment": "helpful",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["feedback_event_id"] == "feedback_123"


def test_eval_candidate_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.feedback_service] = lambda: FakeFeedbackService()
    try:
        response = TestClient(app).post(
            "/runs/run_123/eval-candidates",
            json={
                "actor_id": "local_builder",
                "feedback_event_id": "feedback_123",
                "reason": "great regression case",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["is_eval_candidate"] is True


class ServiceStore:
    def __init__(self, *, fail_decision: bool = False) -> None:
        self.fail_decision = fail_decision
        self.service_action = {
            "service_action_id": "service_action_123",
            "prototype_run_id": "run_123",
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "trace_id": "trace_123",
            "environment": "dev",
            "status": "proposed",
        }
        self.run = {
            "prototype_run_id": "run_123",
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "trace_id": "trace_123",
            "environment": "dev",
        }
        self.feedback = {
            "feedback_event_id": "feedback_123",
            "prototype_run_id": "run_123",
            "message_id": "message_123",
            "metadata_snapshot": {"schema_version": "1", "redaction_status": "redacted", "source": "api"},
        }
        self.updated_status: str | None = None
        self.decisions: list[dict[str, object]] = []
        self.feedback_events: list[dict[str, object]] = []
        self.eval_metadata: dict[str, object] | None = None
        self.audit_events: list[dict[str, object]] = []

    def service_action_by_id(self, action_id: str):
        assert action_id == "service_action_123"
        return self.service_action

    def owner_exists(self, actor_id: str) -> bool:
        return actor_id in {"local_builder", "local_reviewer"}

    def actor_has_permission(self, prototype_name: str, actor_id: str, permission: str) -> bool:
        return (prototype_name, actor_id, permission) == ("support_agent", "local_reviewer", "review_action")

    def update_service_action_status(self, service_action_id: str, status: str) -> None:
        assert service_action_id == "service_action_123"
        self.updated_status = status

    def insert_audit_event(self, row: dict[str, object]) -> str:
        audit_event_id = f"audit_{len(self.audit_events) + 1}"
        self.audit_events.append({"audit_event_id": audit_event_id, **row})
        return audit_event_id

    def insert_service_action_decision(self, row: dict[str, object]) -> str:
        self.decisions.append(row)
        return "decision_123"

    def decide_service_action(
        self,
        service_action_id: str,
        new_status: str,
        audit_event: dict[str, object],
        decision: dict[str, object],
    ) -> tuple[str, str]:
        if self.fail_decision:
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Service action is no longer pending review",
                component="supabase_store",
                retryable=False,
                details={"service_action_id": service_action_id},
            )
        self.update_service_action_status(service_action_id, new_status)
        audit_event_id = self.insert_audit_event(audit_event)
        decision_id = self.insert_service_action_decision({"audit_event_id": audit_event_id, **decision})
        return audit_event_id, decision_id

    def run_by_id(self, run_id: str):
        assert run_id == "run_123"
        return self.run

    def message_belongs_to_run(self, run_id: str, message_id: str) -> bool:
        return (run_id, message_id) == ("run_123", "message_123")

    def insert_feedback_event(self, row: dict[str, object]) -> str:
        self.feedback_events.append(row)
        return "feedback_123"

    def feedback_event_by_id(self, feedback_event_id: str):
        assert feedback_event_id == "feedback_123"
        return self.feedback

    def mark_feedback_eval_candidate(
        self,
        feedback_event_id: str,
        metadata_snapshot: dict[str, object],
    ) -> None:
        assert feedback_event_id == "feedback_123"
        self.eval_metadata = metadata_snapshot


class _DecisionResult:
    def __init__(self, data: list[dict[str, object]] | None = None) -> None:
        self.data = data or []

    def execute(self) -> "_DecisionResult":
        return self


class _DecisionTable:
    def __init__(self, client: "_PartialDecisionClient", table_name: str) -> None:
        self.client = client
        self.table_name = table_name
        self.mode = "select"
        self.payload: dict[str, object] = {}
        self.filters: list[tuple[str, object]] = []

    def update(self, payload: dict[str, object]) -> "_DecisionTable":
        self.mode = "update"
        self.payload = payload
        return self

    def insert(self, payload: dict[str, object]) -> "_DecisionTable":
        self.mode = "insert"
        self.payload = payload
        return self

    def eq(self, column: str, value: object) -> "_DecisionTable":
        self.filters.append((column, value))
        return self

    def execute(self) -> _DecisionResult:
        if self.table_name == "service_actions" and self.mode == "update":
            service_action_id = _filter_value(self.filters, "service_action_id")
            status_filter = _filter_value(self.filters, "status")
            if service_action_id != self.client.service_action["service_action_id"]:
                return _DecisionResult()
            if status_filter is not None and status_filter != self.client.service_action["status"]:
                return _DecisionResult()
            self.client.service_action.update(self.payload)
            return _DecisionResult([dict(self.client.service_action)])
        if self.table_name == "audit_events" and self.mode == "insert":
            self.client.audit_events.append(dict(self.payload))
            return _DecisionResult([dict(self.payload)])
        if self.table_name == "service_action_decisions" and self.mode == "insert":
            if self.client.fail_decision:
                raise RuntimeError("decision insert failed")
            self.client.decisions.append(dict(self.payload))
            return _DecisionResult([dict(self.payload)])
        raise AssertionError(f"unexpected {self.table_name} {self.mode}")


class _PartialDecisionClient:
    def __init__(self) -> None:
        self.fail_decision = True
        self.service_action: dict[str, object] = {
            "service_action_id": "service_action_123",
            "status": "proposed",
            "decided_at": None,
        }
        self.audit_events: list[dict[str, object]] = []
        self.decisions: list[dict[str, object]] = []

    def table(self, table_name: str) -> _DecisionTable:
        return _DecisionTable(self, table_name)

    def rpc(self, function_name: str, params: dict[str, object]) -> _DecisionResult:
        assert function_name == "decide_service_action_transaction"
        assert params["p_service_action_id"] == "service_action_123"
        if self.fail_decision:
            raise RuntimeError("decision insert failed")
        return _DecisionResult(
            [
                {
                    "audit_event_id": params["p_audit_event_id"],
                    "service_action_decision_id": params["p_decision_id"],
                }
            ]
        )


def _filter_value(filters: list[tuple[str, object]], column: str) -> object | None:
    for candidate_column, value in filters:
        if candidate_column == column:
            return value
    return None


def test_action_decision_service_redacts_reason_and_updates_status() -> None:
    store = ServiceStore()
    service = ActionDecisionService(store)  # type: ignore[arg-type]

    result = service.decide("service_action_123", "local_reviewer", "reject", "contains sk-secret")

    assert result["status"] == "rejected"
    assert store.updated_status == "rejected"
    assert store.decisions[0]["service_action_id"] == "service_action_123"
    assert store.decisions[0]["reason_redacted"] == "contains [REDACTED]"
    assert store.audit_events[0]["event_type"] == "service_action.decided"


def test_supabase_store_decision_failure_leaves_no_false_audit_evidence() -> None:
    client = _PartialDecisionClient()
    store = SupabasePlatformStore(client)  # type: ignore[arg-type]

    with pytest.raises(PlatformError) as exc:
        store.decide_service_action(
            "service_action_123",
            "confirmed_local_only",
            {
                "event_type": "service_action.decided",
                "prototype_name": "support_agent",
                "prototype_namespace": "support.local.support_agent",
                "prototype_version_id": "version_123",
                "prototype_run_id": "run_123",
                "actor_id": "local_reviewer",
                "trace_id": "trace_123",
                "environment": "dev",
                "status": "succeeded",
                "metadata_snapshot": {"service_action_id": "service_action_123"},
            },
            {
                "service_action_id": "service_action_123",
                "reviewer_actor_id": "local_reviewer",
                "decision": "confirm_local_only",
                "reason_redacted": "safe",
                "metadata_snapshot": {"schema_version": "1"},
            },
        )

    assert exc.value.error_code == "RUNTIME_ERROR"
    assert client.service_action["status"] == "proposed"
    assert client.service_action["decided_at"] is None
    assert client.audit_events == []
    assert client.decisions == []


def test_feedback_service_records_and_marks_eval_candidate() -> None:
    store = ServiceStore()
    service = FeedbackService(store)  # type: ignore[arg-type]

    recorded = service.record_feedback("run_123", "local_builder", "message_123", "thumbs_down", "bad sk-secret", False)
    marked = service.mark_eval_candidate("run_123", "local_reviewer", None, "feedback_123", "case sk-secret")

    assert recorded["feedback_event_id"] == "feedback_123"
    assert store.feedback_events[0]["comment_redacted"] == "bad [REDACTED]"
    assert marked["is_eval_candidate"] is True
    assert store.eval_metadata == {
        "schema_version": "1",
        "redaction_status": "redacted",
        "source": "api",
        "eval_candidate_reason": "case [REDACTED]",
    }


def test_feedback_service_rejects_reviewer_created_feedback() -> None:
    store = ServiceStore()
    service = FeedbackService(store)  # type: ignore[arg-type]

    with pytest.raises(Exception) as exc:
        service.record_feedback("run_123", "local_reviewer", "message_123", "neutral", "reviewer note", False)

    assert getattr(exc.value, "error_code") == "AUTH_DENIED"


def test_action_decision_service_adds_context_to_store_policy_error() -> None:
    store = ServiceStore(fail_decision=True)
    service = ActionDecisionService(store)  # type: ignore[arg-type]

    with pytest.raises(Exception) as exc:
        service.decide("service_action_123", "local_reviewer", "confirm_local_only", None)

    assert getattr(exc.value, "error_code") == "POLICY_DENIED"
    assert getattr(exc.value, "prototype_run_id") == "run_123"
