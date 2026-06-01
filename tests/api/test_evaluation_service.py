from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from apps.api.services.evaluations import EvaluationService
from apps.api.services.mlflow_eval import JudgeMode, MlflowCaseResult, MlflowEvaluationResult
from platform_sdk.errors import PlatformError


class FakeStore:
    def __init__(self) -> None:
        self.prototype = {
            "name": "support_agent",
            "namespace": "support.local.support_agent",
            "active_version_id": "version_123",
            "environment": "dev",
        }
        self.version = {
            "prototype_version_id": "version_123",
            "prototype_name": "support_agent",
            "namespace": "support.local.support_agent",
            "status": "active",
        }
        self.evaluation_runs: list[dict[str, Any]] = []
        self.items: list[dict[str, Any]] = []
        self.scores: list[dict[str, Any]] = []
        self.audit_events: list[dict[str, Any]] = []
        self.eval_candidates: list[dict[str, Any]] = []

    def active_prototype(self, name: str) -> dict[str, Any] | None:
        assert name == "support_agent"
        return self.prototype

    def version_by_id(self, version_id: str) -> dict[str, Any] | None:
        assert version_id == "version_123"
        return self.version

    def insert_evaluation_run(self, row: dict[str, Any]) -> str:
        evaluation_run_id = "eval_run_123"
        self.evaluation_runs.append({"evaluation_run_id": evaluation_run_id, **row})
        return evaluation_run_id

    def update_evaluation_run(self, evaluation_run_id: str, updates: dict[str, Any]) -> None:
        assert evaluation_run_id == "eval_run_123"
        self.evaluation_runs[-1].update(updates)

    def insert_evaluation_item(self, row: dict[str, Any]) -> str:
        evaluation_item_id = f"eval_item_{len(self.items) + 1}"
        self.items.append({"evaluation_item_id": evaluation_item_id, **row})
        return evaluation_item_id

    def insert_evaluation_score(self, row: dict[str, Any]) -> str:
        evaluation_score_id = f"eval_score_{len(self.scores) + 1}"
        self.scores.append({"evaluation_score_id": evaluation_score_id, **row})
        return evaluation_score_id

    def insert_audit_event(self, event: dict[str, Any]) -> str:
        audit_event_id = f"audit_{len(self.audit_events) + 1}"
        self.audit_events.append({"audit_event_id": audit_event_id, **event})
        return audit_event_id

    def eval_candidate_feedback(self, prototype_name: str) -> list[dict[str, Any]]:
        assert prototype_name == "support_agent"
        return self.eval_candidates


class FakeRunService:
    def __init__(self) -> None:
        self.created_runs: list[dict[str, Any]] = []

    def create_run(
        self,
        prototype_name: str,
        actor_id: str,
        session_id: str | None,
        prototype_version_id: str | None,
    ) -> dict[str, Any]:
        run_id = f"run_{len(self.created_runs) + 1}"
        row = {
            "prototype_run_id": run_id,
            "trace_id": f"trace_{len(self.created_runs) + 1}",
            "prototype_name": prototype_name,
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": prototype_version_id or "version_123",
            "actor_id": actor_id,
            "session_id": session_id or f"session_{len(self.created_runs) + 1}",
            "model_alias": "support.fast",
            "status": "created",
        }
        self.created_runs.append(row)
        return row

    async def execute_message(self, run_id: str, message: str) -> dict[str, Any]:
        if "unknown CRM" in message:
            return {
                "prototype_run_id": run_id,
                "status": "failed",
                "assistant_message": "",
                "error_code": "POLICY_DENIED",
            }
        return {"prototype_run_id": run_id, "status": "succeeded", "assistant_message": "Support response"}

    def read_run(self, run_id: str) -> dict[str, Any]:
        if run_id == "run_5":
            return {
                "prototype_run_id": run_id,
                "trace_id": "trace_5",
                "status": "failed",
                "error_code": "POLICY_DENIED",
                "messages": [],
                "tool_calls": [],
                "service_actions": [],
                "audit_event_ids": ["audit_failed"],
            }
        return {
            "prototype_run_id": run_id,
            "trace_id": run_id.replace("run", "trace"),
            "status": "succeeded",
            "error_code": None,
            "messages": [{"role": "assistant", "content_redacted": "Support response"}],
            "tool_calls": [{"tool_name": "support-kb.search", "status": "succeeded"}],
            "service_actions": [{"status": "proposed", "connector_name": "jira", "connector_action": "create_ticket"}],
            "audit_event_ids": ["audit_123"],
            "audit_events": [{"audit_event_id": "audit_123", "event_type": "connector.tool_call.succeeded"}],
        }


class FakeMlflowAdapter:
    def __init__(self, *, include_mlflow_score: bool = False, case_results: list[MlflowCaseResult] | None = None) -> None:
        self.include_mlflow_score = include_mlflow_score
        self.case_results = case_results
        self.predictions: list[dict[str, Any]] = []

    def evaluate_cases(self, *, cases, predict_fn, platform_scores, judge_mode):
        self.predictions = [predict_fn(case.mlflow_record()) for case in cases]
        if self.case_results is not None:
            case_results = self.case_results
        else:
            case_results = [
                MlflowCaseResult(
                    case_id=case.case_id,
                    mlflow_run_id="mlflow_run_123",
                    mlflow_trace_id=None,
                    score_summary={
                        **(
                            {
                                "correctness": {
                                    "scorer_kind": "mlflow_builtin",
                                    "score_value": 0.9,
                                    "passed": True,
                                    "rationale_redacted": "Looks correct",
                                    "metadata_snapshot": {"schema_version": "1"},
                                }
                            }
                            if self.include_mlflow_score
                            else {}
                        ),
                        "platform_contract": {
                            "score_value": score.score_value,
                            "passed": score.passed,
                            "rationale_redacted": score.rationale_redacted,
                        },
                    },
                    reason_codes=score.reason_codes,
                )
                for case, score in zip(cases, platform_scores, strict=True)
            ]
        return MlflowEvaluationResult(
            mlflow_run_id="mlflow_run_123",
            mlflow_experiment_id="experiment_123",
            mlflow_dataset_id=None,
            reason_codes=[],
            case_results=case_results,
        )


def test_evaluation_service_runs_cases_through_run_service() -> None:
    store = FakeStore()
    run_service = FakeRunService()
    mlflow_adapter = FakeMlflowAdapter()
    service = EvaluationService(
        store=store,
        run_service=run_service,
        mlflow_adapter=mlflow_adapter,
        prototypes_root=Path("prototypes"),
    )

    result = asyncio.run(
        service.run_evaluation(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["support_agent_case_001", "support_agent_case_002"],
            include_eval_candidates=False,
            judge_mode=JudgeMode.DISABLED,
        )
    )

    assert result["evaluation_run_id"] == "eval_run_123"
    assert result["case_count"] == 2
    assert result["status"] == "passed"
    assert result["latency_min_ms"] == store.evaluation_runs[-1]["latency_min_ms"]
    assert result["latency_p50_ms"] == store.evaluation_runs[-1]["latency_p50_ms"]
    assert result["latency_p95_ms"] == store.evaluation_runs[-1]["latency_p95_ms"]
    assert result["latency_max_ms"] == store.evaluation_runs[-1]["latency_max_ms"]
    assert len(run_service.created_runs) == 2
    assert store.evaluation_runs[-1]["pass_count"] == 2
    assert store.items[0]["prototype_run_id"] == "run_1"
    assert store.scores[0]["scorer_name"] == "platform_contract"
    assert mlflow_adapter.predictions[0]["assistant_message"] == "Support response"
    assert mlflow_adapter.predictions[0]["status"] == "succeeded"


def test_evaluation_service_persists_mlflow_scores() -> None:
    store = FakeStore()
    service = EvaluationService(
        store=store,
        run_service=FakeRunService(),
        mlflow_adapter=FakeMlflowAdapter(include_mlflow_score=True),
        prototypes_root=Path("prototypes"),
    )

    asyncio.run(
        service.run_evaluation(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["support_agent_case_001"],
            include_eval_candidates=False,
            judge_mode=JudgeMode.DISABLED,
        )
    )

    assert [score["scorer_name"] for score in store.scores] == ["correctness", "platform_contract"]
    assert store.scores[0]["scorer_kind"] == "mlflow_builtin"
    assert store.scores[0]["score_value"] == 0.9


def test_evaluation_service_records_expected_create_run_auth_failure() -> None:
    class AuthFailingRunService(FakeRunService):
        def create_run(
            self,
            prototype_name: str,
            actor_id: str,
            session_id: str | None,
            prototype_version_id: str | None,
        ) -> dict[str, Any]:
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor is unknown",
                component="runs",
                retryable=False,
                details={"actor_id": actor_id},
            )

    store = FakeStore()
    service = EvaluationService(
        store=store,
        run_service=AuthFailingRunService(),
        mlflow_adapter=FakeMlflowAdapter(),
        prototypes_root=Path("prototypes"),
    )

    result = asyncio.run(
        service.run_evaluation(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["support_agent_case_003"],
            include_eval_candidates=False,
            judge_mode=JudgeMode.DISABLED,
        )
    )

    assert result["status"] == "passed"
    assert store.items[0]["case_id"] == "support_agent_case_003"
    assert store.items[0]["prototype_run_id"] is None
    assert store.items[0]["output_snapshot"]["error_code"] == "AUTH_DENIED"
    assert store.scores[0]["passed"] is True


def test_evaluation_service_includes_feedback_eval_candidates() -> None:
    store = FakeStore()
    store.eval_candidates.append(
        {
            "feedback_event_id": "feedback_123",
            "prototype_run_id": "run_original",
            "actor_id": "local_builder",
            "input_redacted": "Please re-check the refund policy.",
            "comment_redacted": "Expected a clearer refund answer.",
            "rating": "thumbs_down",
        }
    )
    run_service = FakeRunService()
    service = EvaluationService(
        store=store,
        run_service=run_service,
        mlflow_adapter=FakeMlflowAdapter(),
        prototypes_root=Path("prototypes"),
    )

    result = asyncio.run(
        service.run_evaluation(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["feedback_candidate_feedback_123"],
            include_eval_candidates=True,
            judge_mode=JudgeMode.DISABLED,
        )
    )

    assert result["case_count"] == 1
    assert run_service.created_runs[0]["actor_id"] == "local_builder"
    assert store.items[0]["case_id"] == "feedback_candidate_feedback_123"
    assert store.items[0]["expectations_snapshot"]["source_prototype_run_id"] == "run_original"
    assert store.evaluation_runs[-1]["summary_snapshot"]["include_eval_candidates"] is True
    assert store.evaluation_runs[-1]["summary_snapshot"]["candidate_case_count"] == 1


def test_evaluation_service_finalizes_run_when_mlflow_fails() -> None:
    class FailingMlflowAdapter(FakeMlflowAdapter):
        def evaluate_cases(self, *, cases, predict_fn, platform_scores, judge_mode):
            raise PlatformError(
                error_code="MLFLOW_EVALUATION_ERROR",
                message="MLflow failed",
                component="mlflow_eval",
                retryable=True,
            )

    store = FakeStore()
    service = EvaluationService(
        store=store,
        run_service=FakeRunService(),
        mlflow_adapter=FailingMlflowAdapter(),
        prototypes_root=Path("prototypes"),
    )

    with pytest.raises(PlatformError):
        asyncio.run(
            service.run_evaluation(
                prototype_name="support_agent",
                actor_id="local_builder",
                case_ids=["support_agent_case_001"],
                include_eval_candidates=False,
                judge_mode=JudgeMode.DISABLED,
            )
        )

    assert store.evaluation_runs[-1]["status"] == "error"
    assert store.evaluation_runs[-1]["error_code"] == "MLFLOW_EVALUATION_ERROR"
    assert store.audit_events[-1]["event_type"] == "evaluation.failed"
    assert store.audit_events[-1]["status"] == "failed"


def test_evaluation_service_rejects_missing_mlflow_case_results() -> None:
    store = FakeStore()
    service = EvaluationService(
        store=store,
        run_service=FakeRunService(),
        mlflow_adapter=FakeMlflowAdapter(case_results=[]),
        prototypes_root=Path("prototypes"),
    )

    with pytest.raises(PlatformError) as exc:
        asyncio.run(
            service.run_evaluation(
                prototype_name="support_agent",
                actor_id="local_builder",
                case_ids=["support_agent_case_001"],
                include_eval_candidates=False,
                judge_mode=JudgeMode.DISABLED,
            )
        )

    assert exc.value.error_code == "EVALUATION_RESULT_INVALID"
    assert exc.value.details["missing_case_ids"] == ["support_agent_case_001"]
    assert store.evaluation_runs[-1]["status"] == "error"
