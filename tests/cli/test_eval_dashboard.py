from __future__ import annotations

import asyncio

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
    assert "mlflow_run_id mlflow_run_123" in output


def test_main_accepts_eval_command(monkeypatch) -> None:
    async def fake_platform_eval(**kwargs):
        return 0

    monkeypatch.setattr(evaluation, "platform_eval", fake_platform_eval)

    assert main(["eval", "support_agent", "--actor", "local_builder", "--judge-mode", "disabled"]) == 0


def test_main_accepts_dashboard_command(capsys) -> None:
    assert main(["dashboard"]) == 0
    output = capsys.readouterr().out
    assert "streamlit http://localhost:8501" in output
