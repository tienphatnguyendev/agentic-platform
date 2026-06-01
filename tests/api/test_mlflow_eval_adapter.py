from __future__ import annotations

from typing import Any

import pytest

from apps.api.evaluation.cases import EvalCase
from apps.api.services.evaluation_scoring import PlatformScore
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
from platform_sdk.errors import PlatformError


class FakeMlflowGenAI:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.predictions: list[dict[str, Any]] = []

    def evaluate(self, *, data: list[dict[str, Any]], predict_fn: object, scorers: list[object]) -> object:
        self.calls.append({"data": data, "predict_fn": predict_fn, "scorers": scorers})
        self.predictions = [predict_fn(**record["inputs"]) for record in data]
        return type(
            "FakeEvaluation",
            (),
            {
                "run_id": "mlflow_run_123",
                "metrics": {"correctness/mean": 1.0},
                "tables": {},
            },
        )()


class FakeMlflow:
    def __init__(self) -> None:
        self.genai = FakeMlflowGenAI()
        self.tracking_uri: str | None = None
        self.experiment_name: str | None = None

    def set_tracking_uri(self, uri: str) -> None:
        self.tracking_uri = uri

    def set_experiment(self, name: str) -> None:
        self.experiment_name = name


def _case() -> EvalCase:
    return EvalCase(
        id="support_agent_case_001",
        name="happy_path",
        input="How do I reset my password?",
        case_type="happy_path",
        actor_id="local_builder",
        hard_failure=True,
        allow_nondeterminism=True,
        expectations={"expected_facts": ["reset"]},
        scorers=["correctness", "platform_contract"],
    )


def test_mlflow_adapter_invokes_genai_evaluate() -> None:
    fake_mlflow = FakeMlflow()
    adapter = MlflowEvalAdapter(
        tracking_uri="http://mlflow:5000",
        experiment_name="agentic-platform/support_agent",
        mlflow_module=fake_mlflow,
    )

    result = adapter.evaluate_cases(
        cases=[_case()],
        predict_fn=lambda record: {
            "assistant_message": f"Reset your password from settings for {record['tags']['case_id']}."
        },
        platform_scores=[
            PlatformScore(
                scorer_name="platform_contract",
                scorer_kind="platform_contract",
                score_value=1.0,
                passed=True,
                rationale_redacted="All platform checks passed",
                reason_codes=[],
                metadata_snapshot={"schema_version": "1"},
            )
        ],
        judge_mode=JudgeMode.DISABLED,
    )

    assert fake_mlflow.tracking_uri == "http://mlflow:5000"
    assert fake_mlflow.experiment_name == "agentic-platform/support_agent"
    assert fake_mlflow.genai.calls[0]["data"][0]["tags"]["case_id"] == "support_agent_case_001"
    assert fake_mlflow.genai.predictions == [
        {"assistant_message": "Reset your password from settings for support_agent_case_001."}
    ]
    assert result.mlflow_run_id == "mlflow_run_123"
    assert result.case_results[0].score_summary["platform_contract"]["passed"] is True
    assert result.case_results[0].score_summary["correctness"]["score_value"] == 1.0


def test_mlflow_adapter_records_judge_unavailable_in_auto_mode() -> None:
    fake_mlflow = FakeMlflow()
    adapter = MlflowEvalAdapter(
        tracking_uri="http://mlflow:5000",
        experiment_name="agentic-platform/support_agent",
        mlflow_module=fake_mlflow,
        judge_route_available=False,
    )

    result = adapter.evaluate_cases(
        cases=[_case()],
        predict_fn=lambda record: {"assistant_message": "Reset your password from settings."},
        platform_scores=[
            PlatformScore(
                scorer_name="platform_contract",
                scorer_kind="platform_contract",
                score_value=1.0,
                passed=True,
                rationale_redacted="All platform checks passed",
                reason_codes=[],
                metadata_snapshot={"schema_version": "1"},
            )
        ],
        judge_mode=JudgeMode.AUTO,
    )

    assert result.reason_codes == ["JUDGE_MODEL_UNAVAILABLE"]
    assert fake_mlflow.genai.calls[0]["scorers"] == []


def test_mlflow_adapter_wraps_platform_score_mismatch() -> None:
    fake_mlflow = FakeMlflow()
    adapter = MlflowEvalAdapter(
        tracking_uri="http://mlflow:5000",
        experiment_name="agentic-platform/support_agent",
        mlflow_module=fake_mlflow,
    )

    with pytest.raises(PlatformError) as exc:
        adapter.evaluate_cases(
            cases=[_case()],
            predict_fn=lambda record: {"assistant_message": "Reset your password from settings."},
            platform_scores=[],
            judge_mode=JudgeMode.DISABLED,
        )

    assert exc.value.error_code == "MLFLOW_EVALUATION_ERROR"
    assert exc.value.component == "mlflow_eval"
    assert exc.value.details["case_count"] == 1
    assert exc.value.details["platform_score_count"] == 0
