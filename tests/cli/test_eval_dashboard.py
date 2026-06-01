from __future__ import annotations

import asyncio
import os

from apps.cli import evaluation
from apps.cli.main import main


class FakeEvaluationService:
    async def run_evaluation(self, *, prototype_name, actor_id, case_ids, include_eval_candidates, judge_mode):
        assert prototype_name == "support_agent"
        assert actor_id == "local_builder"
        assert case_ids == ["support_agent_case_001"]
        assert include_eval_candidates is True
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
            "latency_p50_ms": 1200,
            "latency_p95_ms": 2500,
            "mlflow_run_id": "mlflow_run_123",
        }


def test_eval_command_prints_summary(capsys) -> None:
    exit_code = asyncio.run(
        evaluation.platform_eval(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["support_agent_case_001"],
            include_eval_candidates=True,
            judge_mode="disabled",
            service=FakeEvaluationService(),
        )
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "evaluation_run_id eval_run_123" in output
    assert "pass_rate 1.0" in output
    assert "latency_p50_ms 1200" in output
    assert "latency_p95_ms 2500" in output
    assert "mlflow_run_id mlflow_run_123" in output


def test_main_accepts_eval_command(monkeypatch) -> None:
    captured = {}

    async def fake_platform_eval(**kwargs):
        captured.update(kwargs)
        return 0

    monkeypatch.setattr(evaluation, "platform_eval", fake_platform_eval)

    assert (
        main(
            [
                "eval",
                "support_agent",
                "--actor",
                "local_builder",
                "--case",
                "support_agent_case_001",
                "--include-candidates",
                "--judge-mode",
                "disabled",
            ]
        )
        == 0
    )
    assert captured["prototype_name"] == "support_agent"
    assert captured["actor_id"] == "local_builder"
    assert captured["case_ids"] == ["support_agent_case_001"]
    assert captured["include_eval_candidates"] is True
    assert captured["judge_mode"] == "disabled"


def test_default_eval_service_uses_environment_configuration(monkeypatch) -> None:
    class FakeStore:
        @classmethod
        def from_env(cls):
            return "store"

    class FakeRunService:
        def __init__(self, *, store, prototypes_root):
            self.store = store
            self.prototypes_root = prototypes_root

    class FakeEvaluationService:
        def __init__(self, *, store, run_service, mlflow_adapter, prototypes_root):
            self.store = store
            self.run_service = run_service
            self.mlflow_adapter = mlflow_adapter
            self.prototypes_root = prototypes_root

    monkeypatch.setattr(evaluation, "SupabasePlatformStore", FakeStore)
    monkeypatch.setattr(evaluation, "RunService", FakeRunService)
    monkeypatch.setattr(evaluation, "EvaluationService", FakeEvaluationService)
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://mlflow.local:5000")
    monkeypatch.setenv("PLATFORM_EVAL_JUDGE_MODEL_ALIAS", "judge.fast")

    service = evaluation._default_service()

    assert service.mlflow_adapter.tracking_uri == "http://mlflow.local:5000"
    assert service.mlflow_adapter.judge_route_available is True


def test_main_accepts_dashboard_command(capsys) -> None:
    assert main(["dashboard"]) == 0
    output = capsys.readouterr().out
    assert "streamlit http://localhost:8501" in output
