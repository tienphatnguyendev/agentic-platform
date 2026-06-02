from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main
from apps.api.services.dashboard import DashboardService
from apps.api.storage.supabase_store import KNOWN_DASHBOARD_ERROR_CODES


class FakeDashboardService:
    def summary(self, prototype_name: str | None = None):
        assert prototype_name == "support_agent"
        return {
            "usage": {"run_count": 4, "succeeded_count": 3, "failed_count": 1},
            "latency": {"p50_ms": 1200, "p95_ms": 2500},
            "errors": {"POLICY_DENIED": 1},
            "auth_denials": {"count": 1},
            "proposed_actions": {"proposed": 1, "confirmed_local_only": 0, "rejected": 0},
            "action_decisions": {"count": 0},
            "feedback": {"thumbs_up": 1, "thumbs_down": 0, "neutral": 0, "eval_candidates": 1},
            "evaluations": {"latest_status": "passed", "latest_pass_rate": 1.0},
        }

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25):
        assert prototype_name == "support_agent"
        assert limit == 10
        return [{"prototype_run_id": "run_123", "status": "succeeded"}]

    def errors(self, prototype_name: str | None = None):
        return [{"error_code": "POLICY_DENIED", "count": 1}]


def test_dashboard_summary_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/summary?prototype_name=support_agent")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["usage"]["run_count"] == 4
    assert body["evaluations"]["latest_pass_rate"] == 1.0
    assert "secret" not in repr(body).lower()


def test_dashboard_runs_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/runs?prototype_name=support_agent&limit=10")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["runs"][0]["prototype_run_id"] == "run_123"


def test_dashboard_runs_route_rejects_unbounded_limit() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/runs?limit=10000")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


def test_dashboard_errors_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/errors?prototype_name=support_agent")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["errors"][0]["error_code"] == "POLICY_DENIED"


class FakeDashboardStore:
    def __init__(self) -> None:
        self.recent_limit: int | None = None
        self.runs = [
            {
                "prototype_run_id": "run_1",
                "status": "succeeded",
                "error_code": None,
                "started_at": "2026-06-01T00:00:00+00:00",
                "completed_at": "2026-06-01T00:00:01+00:00",
            },
            {
                "prototype_run_id": "run_2",
                "status": "failed",
                "error_code": "AUTH_DENIED",
                "started_at": "not-a-date",
                "completed_at": "2026-06-01T00:00:03+00:00",
            },
        ]

    def dashboard_run_metrics(self, prototype_name: str | None = None) -> dict[str, object]:
        assert prototype_name == "support_agent"
        return {
            "run_count": 250,
            "succeeded_count": 200,
            "failed_count": 50,
            "error_counts": {"AUTH_DENIED": 30},
            "latency_ms": [1000, 2000, 3000],
        }

    def dashboard_action_metrics(self, prototype_name: str | None = None) -> dict[str, object]:
        assert prototype_name == "support_agent"
        return {
            "proposed_actions": {"proposed": 2, "confirmed_local_only": 1, "rejected": 1},
            "action_decisions": {"count": 2},
        }

    def dashboard_feedback_metrics(self, prototype_name: str | None = None) -> dict[str, int]:
        assert prototype_name == "support_agent"
        return {"thumbs_up": 3, "thumbs_down": 1, "neutral": 2, "eval_candidates": 4}

    def list_evaluation_runs(self, prototype_name: str | None = None, limit: int = 20) -> list[dict[str, object]]:
        assert prototype_name == "support_agent"
        assert limit == 1
        return [{"status": "passed", "pass_rate": 0.95, "evaluation_run_id": "eval_run_123"}]

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25) -> list[dict[str, object]]:
        assert prototype_name == "support_agent"
        self.recent_limit = limit
        return self.runs[:limit]

    def error_rows_for_dashboard(self, prototype_name: str | None = None) -> list[dict[str, object]]:
        assert prototype_name == "support_agent"
        return [row for row in self.runs if row["error_code"]]

    def dashboard_error_counts(self, prototype_name: str | None = None) -> dict[str, int]:
        assert prototype_name == "support_agent"
        return {"AUTH_DENIED": 30}


def test_dashboard_service_uses_authoritative_metrics_and_skips_bad_timestamps() -> None:
    service = DashboardService(FakeDashboardStore())  # type: ignore[arg-type]

    summary = service.summary(prototype_name="support_agent")

    assert summary["usage"]["run_count"] == 250
    assert summary["usage"]["sampled_run_count"] == 3
    assert summary["auth_denials"]["count"] == 30
    assert summary["proposed_actions"] == {"proposed": 2, "confirmed_local_only": 1, "rejected": 1}
    assert summary["action_decisions"] == {"count": 2}
    assert summary["feedback"] == {"thumbs_up": 3, "thumbs_down": 1, "neutral": 2, "eval_candidates": 4}
    assert summary["latency"] == {"p50_ms": 2000, "p95_ms": 3000}


def test_dashboard_service_clamps_recent_run_limit() -> None:
    store = FakeDashboardStore()
    service = DashboardService(store)  # type: ignore[arg-type]

    runs = service.recent_runs(prototype_name="support_agent", limit=10_000)

    assert len(runs) == 2
    assert store.recent_limit == 100


def test_dashboard_service_errors_use_authoritative_error_counts() -> None:
    service = DashboardService(FakeDashboardStore())  # type: ignore[arg-type]

    assert service.errors(prototype_name="support_agent") == [{"error_code": "AUTH_DENIED", "count": 30}]


def test_dashboard_error_counts_include_connector_errors() -> None:
    assert "CONNECTOR_ERROR" in KNOWN_DASHBOARD_ERROR_CODES
