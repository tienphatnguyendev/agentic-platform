from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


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


def test_dashboard_errors_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/errors?prototype_name=support_agent")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["errors"][0]["error_code"] == "POLICY_DENIED"
