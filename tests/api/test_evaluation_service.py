from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from apps.api.services.evaluations import EvaluationService
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvaluationResult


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
    def evaluate_cases(self, *, cases, predict_fn, platform_scores, judge_mode):
        return MlflowEvaluationResult(
            mlflow_run_id="mlflow_run_123",
            mlflow_experiment_id="experiment_123",
            mlflow_dataset_id=None,
            reason_codes=[],
            case_results=[
                type(
                    "CaseResult",
                    (),
                    {
                        "case_id": case.case_id,
                        "mlflow_run_id": "mlflow_run_123",
                        "mlflow_trace_id": None,
                        "score_summary": {
                            "platform_contract": {
                                "score_value": score.score_value,
                                "passed": score.passed,
                                "rationale_redacted": score.rationale_redacted,
                            }
                        },
                        "reason_codes": score.reason_codes,
                    },
                )()
                for case, score in zip(cases, platform_scores, strict=True)
            ],
        )


def test_evaluation_service_runs_cases_through_run_service() -> None:
    store = FakeStore()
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
            case_ids=["support_agent_case_001", "support_agent_case_002"],
            include_eval_candidates=False,
            judge_mode=JudgeMode.DISABLED,
        )
    )

    assert result["evaluation_run_id"] == "eval_run_123"
    assert result["case_count"] == 2
    assert result["status"] == "passed"
    assert len(run_service.created_runs) == 2
    assert store.evaluation_runs[-1]["pass_count"] == 2
    assert store.items[0]["prototype_run_id"] == "run_1"
    assert store.scores[0]["scorer_name"] == "platform_contract"
