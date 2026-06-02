from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeEvaluationService:
    async def run_evaluation(self, *, prototype_name, actor_id, case_ids, include_eval_candidates, judge_mode):
        assert prototype_name == "support_agent"
        assert actor_id == "local_builder"
        assert case_ids == ["support_agent_case_001"]
        assert include_eval_candidates is False
        assert judge_mode.value == "disabled"
        return {
            "evaluation_run_id": "eval_run_123",
            "prototype_name": "support_agent",
            "prototype_version_id": "version_123",
            "status": "passed",
            "case_count": 1,
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1.0,
            "mlflow_run_id": "mlflow_run_123",
        }

    def read_evaluation(self, evaluation_run_id: str):
        assert evaluation_run_id == "eval_run_123"
        return {
            "evaluation_run_id": "eval_run_123",
            "status": "passed",
            "case_count": 1,
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1.0,
            "mlflow_run_id": "mlflow_run_123",
            "items": [{"case_id": "support_agent_case_001", "status": "passed"}],
        }


def test_start_evaluation_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.evaluation_service] = lambda: FakeEvaluationService()
    try:
        response = TestClient(app).post(
            "/evaluations/support_agent/runs",
            json={
                "actor_id": "local_builder",
                "case_ids": ["support_agent_case_001"],
                "include_eval_candidates": False,
                "judge_mode": "disabled",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["evaluation_run_id"] == "eval_run_123"
    assert response.json()["mlflow_run_id"] == "mlflow_run_123"


def test_read_evaluation_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.evaluation_service] = lambda: FakeEvaluationService()
    try:
        response = TestClient(app).get("/evaluations/eval_run_123")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["items"][0]["case_id"] == "support_agent_case_001"
