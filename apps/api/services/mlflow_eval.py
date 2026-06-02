from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from numbers import Real
from typing import Any, Callable

from apps.api.evaluation.cases import EvalCase
from apps.api.services.evaluation_scoring import PlatformScore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class JudgeMode(StrEnum):
    ENABLED = "enabled"
    DISABLED = "disabled"
    AUTO = "auto"


@dataclass(frozen=True)
class MlflowCaseResult:
    case_id: str
    mlflow_run_id: str | None
    mlflow_trace_id: str | None
    score_summary: dict[str, Any]
    reason_codes: list[str]


@dataclass(frozen=True)
class MlflowEvaluationResult:
    mlflow_run_id: str | None
    mlflow_experiment_id: str | None
    mlflow_dataset_id: str | None
    reason_codes: list[str]
    case_results: list[MlflowCaseResult]


class MlflowEvalAdapter:
    def __init__(
        self,
        *,
        tracking_uri: str,
        experiment_name: str,
        mlflow_module: Any | None = None,
        judge_route_available: bool = True,
    ) -> None:
        self.tracking_uri = tracking_uri
        self.experiment_name = experiment_name
        self._mlflow_module = mlflow_module
        self.judge_route_available = judge_route_available

    def _mlflow(self) -> Any:
        if self._mlflow_module is not None:
            return self._mlflow_module
        try:
            import mlflow
        except ImportError as exc:
            raise PlatformError(
                error_code="MLFLOW_EVALUATION_ERROR",
                message="mlflow is required for evaluation",
                component="mlflow_eval",
                retryable=True,
            ) from exc
        return mlflow

    def _scorers_for_mode(self, cases: list[EvalCase], judge_mode: JudgeMode) -> tuple[list[str], list[str]]:
        requested = sorted({scorer for case in cases for scorer in case.scorers if scorer != "platform_contract"})
        if judge_mode == JudgeMode.DISABLED:
            return [], []
        if judge_mode == JudgeMode.AUTO and not self.judge_route_available:
            return [], ["JUDGE_MODEL_UNAVAILABLE"]
        if judge_mode == JudgeMode.ENABLED and not self.judge_route_available:
            raise PlatformError(
                error_code="JUDGE_MODEL_UNAVAILABLE",
                message="Evaluation judge route is not configured",
                component="mlflow_eval",
                retryable=True,
            )
        return requested, []

    def _resolve_scorers(self, mlflow: Any, scorer_names: list[str]) -> list[Any]:
        if not scorer_names:
            return []
        scorers_module = mlflow.genai.scorers
        factories = {
            "correctness": scorers_module.Correctness,
            "relevance_to_query": scorers_module.RelevanceToQuery,
            "safety": scorers_module.Safety,
            "retrieval_groundedness": scorers_module.RetrievalGroundedness,
            "retrieval_relevance": scorers_module.RetrievalRelevance,
            "tool_call_correctness": scorers_module.ToolCallCorrectness,
            "guidelines": lambda: scorers_module.Guidelines(
                guidelines="The response follows the business guidelines declared in the evaluation case."
            ),
        }
        resolved: list[Any] = []
        for scorer_name in scorer_names:
            factory = factories.get(scorer_name)
            if factory is None:
                raise PlatformError(
                    error_code="EVALUATION_SCORER_ERROR",
                    message="Evaluation scorer is not supported",
                    component="mlflow_eval",
                    retryable=False,
                    details={"scorer_name": scorer_name},
                )
            resolved.append(factory())
        return resolved

    def _metric_score_summary(self, evaluation: Any) -> dict[str, Any]:
        metrics = getattr(evaluation, "metrics", {}) or {}
        summary: dict[str, Any] = {}
        if not isinstance(metrics, dict):
            return summary
        for metric_name, metric_value in metrics.items():
            if isinstance(metric_value, bool) or not isinstance(metric_value, Real):
                continue
            scorer_name, _, metric_part = str(metric_name).partition("/")
            if not scorer_name:
                continue
            scorer_summary = summary.setdefault(
                scorer_name,
                {
                    "scorer_kind": "mlflow_builtin",
                    "metadata_snapshot": {"schema_version": "1", "metrics": {}},
                },
            )
            scorer_summary["metadata_snapshot"]["metrics"][str(metric_name)] = float(metric_value)
            if metric_part in {"mean", "score", "score_value"} or "score_value" not in scorer_summary:
                scorer_summary["score_value"] = float(metric_value)
                if 0 <= float(metric_value) <= 1:
                    scorer_summary["passed"] = float(metric_value) >= 0.5
        return summary

    def evaluate_cases(
        self,
        *,
        cases: list[EvalCase],
        predict_fn: Callable[[dict[str, Any]], dict[str, Any]],
        platform_scores: list[PlatformScore],
        judge_mode: JudgeMode,
    ) -> MlflowEvaluationResult:
        if len(cases) != len(platform_scores):
            raise PlatformError(
                error_code="MLFLOW_EVALUATION_ERROR",
                message="Platform score count does not match evaluation case count",
                component="mlflow_eval",
                retryable=False,
                details={"case_count": len(cases), "platform_score_count": len(platform_scores)},
            )
        mlflow = self._mlflow()
        mlflow.set_tracking_uri(self.tracking_uri)
        mlflow.set_experiment(self.experiment_name)
        scorer_names, reason_codes = self._scorers_for_mode(cases, judge_mode)
        scorers = self._resolve_scorers(mlflow, scorer_names)
        records = []
        records_by_case_id: dict[str, dict[str, Any]] = {}
        for case in cases:
            record = case.mlflow_record()
            record = {
                **record,
                "inputs": {**record["inputs"], "_case_id": case.case_id},
            }
            records.append(record)
            records_by_case_id[case.case_id] = record

        def predict_from_inputs(**inputs: Any) -> dict[str, Any]:
            case_id = str(inputs.get("_case_id", ""))
            record = records_by_case_id.get(case_id)
            if record is None:
                raise PlatformError(
                    error_code="EVALUATION_RESULT_INVALID",
                    message="MLflow evaluation requested an unknown case",
                    component="mlflow_eval",
                    retryable=False,
                    details={"case_id": case_id},
                )
            return predict_fn(record)

        try:
            evaluation = mlflow.genai.evaluate(data=records, predict_fn=predict_from_inputs, scorers=scorers)
        except Exception as exc:
            raise PlatformError(
                error_code="MLFLOW_EVALUATION_ERROR",
                message="MLflow GenAI evaluation failed",
                component="mlflow_eval",
                retryable=True,
            ) from exc

        platform_by_case = {case.case_id: score for case, score in zip(cases, platform_scores, strict=True)}
        mlflow_score_summary = self._metric_score_summary(evaluation)
        case_results = [
            MlflowCaseResult(
                case_id=case.case_id,
                mlflow_run_id=getattr(evaluation, "run_id", None),
                mlflow_trace_id=None,
                score_summary={
                    **mlflow_score_summary,
                    "platform_contract": {
                        "score_value": platform_by_case[case.case_id].score_value,
                        "passed": platform_by_case[case.case_id].passed,
                        "rationale_redacted": redact_sensitive_text(platform_by_case[case.case_id].rationale_redacted),
                    }
                },
                reason_codes=list(platform_by_case[case.case_id].reason_codes),
            )
            for case in cases
        ]
        return MlflowEvaluationResult(
            mlflow_run_id=getattr(evaluation, "run_id", None),
            mlflow_experiment_id=None,
            mlflow_dataset_id=None,
            reason_codes=reason_codes,
            case_results=case_results,
        )
