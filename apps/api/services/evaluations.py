from __future__ import annotations

from pathlib import Path
from statistics import median
from time import monotonic
from typing import Any

from apps.api.evaluation.cases import EvalCase, filter_eval_cases, load_eval_cases
from apps.api.services.evaluation_scoring import PlatformScore, score_platform_contract
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
from apps.api.services.runs import RunService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class EvaluationService:
    def __init__(
        self,
        *,
        store: SupabasePlatformStore,
        run_service: RunService,
        mlflow_adapter: MlflowEvalAdapter,
        prototypes_root: Path,
    ) -> None:
        self.store = store
        self.run_service = run_service
        self.mlflow_adapter = mlflow_adapter
        self.prototypes_root = prototypes_root

    async def run_evaluation(
        self,
        *,
        prototype_name: str,
        actor_id: str,
        case_ids: list[str] | None,
        include_eval_candidates: bool,
        judge_mode: JudgeMode,
    ) -> dict[str, Any]:
        prototype = self._active_prototype(prototype_name)
        version = self._active_version(prototype)
        yaml_cases = load_eval_cases(self.prototypes_root / prototype_name)
        candidate_cases = self._candidate_cases(prototype_name) if include_eval_candidates else []
        cases = filter_eval_cases([*yaml_cases, *candidate_cases], case_ids)
        candidate_case_ids = {case.case_id for case in candidate_cases}
        selected_candidate_case_count = sum(1 for case in cases if case.case_id in candidate_case_ids)
        summary_snapshot = {
            "schema_version": "1",
            "include_eval_candidates": include_eval_candidates,
            "candidate_case_count": selected_candidate_case_count,
        }
        evaluation_run_id = self.store.insert_evaluation_run(
            {
                "prototype_name": prototype["name"],
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version["prototype_version_id"],
                "actor_id": actor_id,
                "environment": prototype.get("environment", "dev"),
                "status": "running",
                "case_count": len(cases),
                "summary_snapshot": summary_snapshot,
            }
        )
        self._audit(prototype, version, actor_id, evaluation_run_id, "evaluation.started", "succeeded", None, {})

        case_runs: dict[str, dict[str, Any]] = {}
        platform_scores: list[PlatformScore] = []
        latencies: dict[str, int] = {}
        try:
            for case in cases:
                started = monotonic()
                run_read_model = await self._run_case(prototype_name, version["prototype_version_id"], case)
                latencies[case.case_id] = int((monotonic() - started) * 1000)
                case_runs[case.case_id] = run_read_model
                platform_scores.append(score_platform_contract(case, run_read_model))

            mlflow_result = self.mlflow_adapter.evaluate_cases(
                cases=cases,
                predict_fn=lambda record: self._prediction_for_record(record, case_runs),
                platform_scores=platform_scores,
                judge_mode=judge_mode,
            )

            platform_scores_by_case = {
                case.case_id: score for case, score in zip(cases, platform_scores, strict=True)
            }
            mlflow_results_by_case = self._validated_mlflow_results(cases, mlflow_result.case_results)
            pass_count = 0
            fail_count = 0
            error_count = 0
            reason_code_counts: dict[str, int] = {}

            for case in cases:
                run_read_model = case_runs[case.case_id]
                score = platform_scores_by_case[case.case_id]
                case_result = mlflow_results_by_case[case.case_id]
                status = "passed" if score.passed else "failed"
                if run_read_model.get("status") == "failed" and not case.expectations.get("expected_error_code"):
                    status = "error"

                if status == "passed":
                    pass_count += 1
                elif status == "failed":
                    fail_count += 1
                else:
                    error_count += 1

                item_reason_codes = [*case_result.reason_codes, *mlflow_result.reason_codes]
                for reason_code in item_reason_codes:
                    reason_code_counts[reason_code] = reason_code_counts.get(reason_code, 0) + 1

                evaluation_item_id = self.store.insert_evaluation_item(
                    {
                        "evaluation_run_id": evaluation_run_id,
                        "case_id": case.case_id,
                        "case_name": case.name,
                        "case_type": case.case_type,
                        "prototype_run_id": run_read_model.get("prototype_run_id"),
                        "trace_id": run_read_model.get("trace_id"),
                        "mlflow_run_id": case_result.mlflow_run_id,
                        "mlflow_trace_id": case_result.mlflow_trace_id,
                        "status": status,
                        "hard_failure": case.hard_failure,
                        "latency_ms": latencies[case.case_id],
                        "reason_codes": item_reason_codes,
                        "score_summary": case_result.score_summary,
                        "expectations_snapshot": {"schema_version": "1", **case.expectations},
                        "output_snapshot": self._output_snapshot(run_read_model),
                    }
                )
                self._insert_scores(evaluation_item_id, case_result.score_summary)

            status = "passed" if fail_count == 0 and error_count == 0 else "failed"
            summary = self._summary(latencies=list(latencies.values()))
            pass_rate = pass_count / len(cases) if cases else 0
            self.store.update_evaluation_run(
                evaluation_run_id,
                {
                    "status": status,
                    "pass_count": pass_count,
                    "fail_count": fail_count,
                    "error_count": error_count,
                    "pass_rate": pass_rate,
                    "latency_min_ms": summary["latency_min_ms"],
                    "latency_p50_ms": summary["latency_p50_ms"],
                    "latency_p95_ms": summary["latency_p95_ms"],
                    "latency_max_ms": summary["latency_max_ms"],
                    "reason_code_counts": reason_code_counts,
                    "mlflow_experiment_id": mlflow_result.mlflow_experiment_id,
                    "mlflow_run_id": mlflow_result.mlflow_run_id,
                    "mlflow_dataset_id": mlflow_result.mlflow_dataset_id,
                    "summary_snapshot": {**summary_snapshot, "judge_mode": judge_mode.value},
                },
            )
            self._audit(
                prototype,
                version,
                actor_id,
                evaluation_run_id,
                "evaluation.completed",
                "succeeded",
                None,
                {"status": status},
            )
            return {
                "evaluation_run_id": evaluation_run_id,
                "prototype_name": prototype_name,
                "prototype_version_id": version["prototype_version_id"],
                "status": status,
                "case_count": len(cases),
                "pass_count": pass_count,
                "fail_count": fail_count,
                "error_count": error_count,
                "pass_rate": pass_rate,
                "latency_min_ms": summary["latency_min_ms"],
                "latency_p50_ms": summary["latency_p50_ms"],
                "latency_p95_ms": summary["latency_p95_ms"],
                "latency_max_ms": summary["latency_max_ms"],
                "mlflow_run_id": mlflow_result.mlflow_run_id,
            }
        except PlatformError as exc:
            self._finalize_failed_evaluation(
                evaluation_run_id=evaluation_run_id,
                prototype=prototype,
                version=version,
                actor_id=actor_id,
                error_code=exc.error_code,
                latencies=list(latencies.values()),
            )
            raise
        except Exception as exc:
            self._finalize_failed_evaluation(
                evaluation_run_id=evaluation_run_id,
                prototype=prototype,
                version=version,
                actor_id=actor_id,
                error_code="EVALUATION_RUNTIME_ERROR",
                latencies=list(latencies.values()),
            )
            raise PlatformError(
                error_code="EVALUATION_RUNTIME_ERROR",
                message="Evaluation orchestration failed",
                component="evaluations",
                retryable=True,
                details={"evaluation_run_id": evaluation_run_id},
            ) from exc

    def _candidate_cases(self, prototype_name: str) -> list[EvalCase]:
        cases: list[EvalCase] = []
        for row in self.store.eval_candidate_feedback(prototype_name):
            feedback_event_id = str(row.get("feedback_event_id", "")).strip()
            candidate_input = str(row.get("input_redacted", "")).strip()
            if not feedback_event_id or not candidate_input:
                continue
            expectations: dict[str, Any] = {
                "source_feedback_event_id": feedback_event_id,
                "source_prototype_run_id": row.get("prototype_run_id"),
                "feedback_rating": row.get("rating"),
            }
            comment = str(row.get("comment_redacted", "")).strip()
            if comment:
                expectations["business_guidelines"] = [comment]
            cases.append(
                EvalCase(
                    id=f"feedback_candidate_{feedback_event_id}",
                    name=f"Feedback candidate {feedback_event_id}",
                    input=redact_sensitive_text(candidate_input),
                    case_type="happy_path",
                    actor_id=str(row.get("actor_id") or "local_builder"),
                    hard_failure=False,
                    allow_nondeterminism=True,
                    expectations=expectations,
                    scorers=["platform_contract"],
                )
            )
        return cases

    async def _run_case(self, prototype_name: str, prototype_version_id: str, case: EvalCase) -> dict[str, Any]:
        try:
            run = self.run_service.create_run(
                prototype_name=prototype_name,
                actor_id=case.actor_id,
                session_id=None,
                prototype_version_id=prototype_version_id,
            )
        except PlatformError as exc:
            if case.expectations.get("expected_error_code") == exc.error_code:
                return self._expected_create_run_error(case, exc)
            raise
        try:
            await self.run_service.execute_message(run["prototype_run_id"], case.input)
        except PlatformError:
            pass
        return self.run_service.read_run(run["prototype_run_id"])

    def _expected_create_run_error(self, case: EvalCase, exc: PlatformError) -> dict[str, Any]:
        return {
            "prototype_run_id": None,
            "trace_id": None,
            "status": "failed",
            "error_code": exc.error_code,
            "messages": [],
            "model_calls": [],
            "tool_calls": [],
            "service_actions": [],
            "service_action_decisions": [],
            "feedback_events": [],
            "audit_events": [],
            "audit_event_ids": [],
            "expected_error": {
                "case_id": case.case_id,
                "component": exc.component,
                "message": redact_sensitive_text(exc.message),
            },
        }

    def read_evaluation(self, evaluation_run_id: str) -> dict[str, Any]:
        run = self.store.evaluation_run_by_id(evaluation_run_id)
        if run is None:
            raise PlatformError(
                error_code="NOT_FOUND",
                message="Evaluation run was not found",
                component="evaluations",
                retryable=False,
                details={"evaluation_run_id": evaluation_run_id},
            )
        items = self.store.evaluation_items_for_run(evaluation_run_id)
        return {**run, "items": items}

    def _prediction_for_record(self, record: dict[str, Any], case_runs: dict[str, dict[str, Any]]) -> dict[str, Any]:
        case_id = str(record.get("tags", {}).get("case_id", ""))
        run_read_model = case_runs.get(case_id)
        if run_read_model is None:
            raise PlatformError(
                error_code="EVALUATION_RESULT_INVALID",
                message="MLflow requested an unknown evaluation case",
                component="evaluations",
                retryable=False,
                details={"case_id": case_id},
            )
        assistant_messages = [
            redact_sensitive_text(str(message.get("content_redacted", "")))
            for message in run_read_model.get("messages", [])
            if message.get("role") == "assistant"
        ]
        return {
            "assistant_message": "\n".join(assistant_messages),
            "status": run_read_model.get("status"),
            "error_code": run_read_model.get("error_code"),
            "tool_calls": run_read_model.get("tool_calls", []),
            "service_actions": run_read_model.get("service_actions", []),
            "audit_events": run_read_model.get("audit_events", []),
        }

    def _validated_mlflow_results(self, cases: list[EvalCase], results: list[Any]) -> dict[str, Any]:
        expected_ids = [case.case_id for case in cases]
        result_ids = [str(result.case_id) for result in results]
        duplicate_ids = sorted({case_id for case_id in result_ids if result_ids.count(case_id) > 1})
        missing_ids = sorted(set(expected_ids) - set(result_ids))
        extra_ids = sorted(set(result_ids) - set(expected_ids))
        if duplicate_ids or missing_ids or extra_ids:
            raise PlatformError(
                error_code="EVALUATION_RESULT_INVALID",
                message="MLflow evaluation case results did not match requested cases",
                component="evaluations",
                retryable=True,
                details={
                    "missing_case_ids": missing_ids,
                    "duplicate_case_ids": duplicate_ids,
                    "extra_case_ids": extra_ids,
                },
            )
        return {str(result.case_id): result for result in results}

    def _output_snapshot(self, run_read_model: dict[str, Any]) -> dict[str, Any]:
        return {
            "schema_version": "1",
            "redaction_status": "redacted",
            "status": run_read_model.get("status"),
            "error_code": run_read_model.get("error_code"),
            "assistant_messages": [
                redact_sensitive_text(str(message.get("content_redacted", "")))
                for message in run_read_model.get("messages", [])
                if message.get("role") == "assistant"
            ],
        }

    def _insert_scores(self, evaluation_item_id: str, score_summary: dict[str, Any]) -> None:
        for scorer_name, summary in score_summary.items():
            if not isinstance(summary, dict):
                continue
            self.store.insert_evaluation_score(
                {
                    "evaluation_item_id": evaluation_item_id,
                    "scorer_name": scorer_name,
                    "scorer_kind": summary.get(
                        "scorer_kind",
                        "platform_contract" if scorer_name == "platform_contract" else "mlflow_builtin",
                    ),
                    "score_value": summary.get("score_value"),
                    "passed": bool(summary.get("passed", False)),
                    "rationale_redacted": redact_sensitive_text(str(summary.get("rationale_redacted", ""))),
                    "metadata_snapshot": summary.get("metadata_snapshot", {"schema_version": "1"}),
                }
            )

    def _finalize_failed_evaluation(
        self,
        *,
        evaluation_run_id: str,
        prototype: dict[str, Any],
        version: dict[str, Any],
        actor_id: str,
        error_code: str,
        latencies: list[int],
    ) -> None:
        summary = self._summary(latencies=latencies)
        self.store.update_evaluation_run(
            evaluation_run_id,
            {
                "status": "error",
                "error_code": error_code,
                "latency_min_ms": summary["latency_min_ms"],
                "latency_p50_ms": summary["latency_p50_ms"],
                "latency_p95_ms": summary["latency_p95_ms"],
                "latency_max_ms": summary["latency_max_ms"],
            },
        )
        self._audit(
            prototype,
            version,
            actor_id,
            evaluation_run_id,
            "evaluation.failed",
            "failed",
            error_code,
            {},
        )

    def _active_prototype(self, name: str) -> dict[str, Any]:
        prototype = self.store.active_prototype(name)
        if not prototype or not prototype.get("active_version_id"):
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype is not available for evaluation",
                component="evaluations",
                retryable=False,
                details={"prototype_name": name},
            )
        return prototype

    def _active_version(self, prototype: dict[str, Any]) -> dict[str, Any]:
        version = self.store.version_by_id(prototype["active_version_id"])
        if not version or version.get("status") != "active":
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype active version is not available for evaluation",
                component="evaluations",
                retryable=False,
                details={"prototype_name": prototype["name"]},
            )
        return version

    def _audit(
        self,
        prototype: dict[str, Any],
        version: dict[str, Any],
        actor_id: str,
        evaluation_run_id: str,
        event_type: str,
        status: str,
        error_code: str | None,
        metadata: dict[str, Any],
    ) -> str:
        return self.store.insert_audit_event(
            {
                "event_type": event_type,
                "prototype_name": prototype["name"],
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version["prototype_version_id"],
                "actor_id": actor_id,
                "environment": prototype.get("environment", "dev"),
                "status": status,
                "error_code": error_code,
                "metadata_snapshot": {
                    "schema_version": "1",
                    "evaluation_run_id": evaluation_run_id,
                    **metadata,
                },
            }
        )

    def _summary(self, latencies: list[int]) -> dict[str, int | None]:
        if not latencies:
            return {
                "latency_min_ms": None,
                "latency_p50_ms": None,
                "latency_p95_ms": None,
                "latency_max_ms": None,
            }
        ordered = sorted(latencies)
        p95_index = min(len(ordered) - 1, int(round((len(ordered) - 1) * 0.95)))
        return {
            "latency_min_ms": ordered[0],
            "latency_p50_ms": int(median(ordered)),
            "latency_p95_ms": ordered[p95_index],
            "latency_max_ms": ordered[-1],
        }
