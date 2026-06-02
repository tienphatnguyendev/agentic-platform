from __future__ import annotations

import os
from pathlib import Path

from apps.api.services.evaluations import EvaluationService
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
from apps.api.services.runs import RunService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


def _default_service() -> EvaluationService:
    root = Path(__file__).resolve().parents[2]
    store = SupabasePlatformStore.from_env()
    run_service = RunService(store=store, prototypes_root=root / "prototypes")
    return EvaluationService(
        store=store,
        run_service=run_service,
        mlflow_adapter=MlflowEvalAdapter(
            tracking_uri=os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"),
            experiment_name="agentic-platform/support_agent",
            judge_route_available=bool(os.getenv("PLATFORM_EVAL_JUDGE_MODEL_ALIAS")),
        ),
        prototypes_root=root / "prototypes",
    )


def _print_error(error: PlatformError) -> None:
    body = error.to_dict()["error"]
    print(f"issue {body['error_code']}: {body['message']}")


async def platform_eval(
    *,
    prototype_name: str,
    actor_id: str,
    case_ids: list[str] | None,
    include_eval_candidates: bool,
    judge_mode: str,
    service: object | None = None,
) -> int:
    try:
        selected = service or _default_service()
        result = await selected.run_evaluation(
            prototype_name=prototype_name,
            actor_id=actor_id,
            case_ids=case_ids,
            include_eval_candidates=include_eval_candidates,
            judge_mode=JudgeMode(judge_mode),
        )
    except PlatformError as exc:
        _print_error(exc)
        return 1

    print(f"evaluation_run_id {result['evaluation_run_id']}")
    print(f"prototype_name {result['prototype_name']}")
    print(f"prototype_version_id {result['prototype_version_id']}")
    print(f"status {result['status']}")
    print(f"case_count {result['case_count']}")
    print(f"pass_count {result['pass_count']}")
    print(f"fail_count {result['fail_count']}")
    print(f"error_count {result['error_count']}")
    print(f"pass_rate {result['pass_rate']}")
    if "latency_p50_ms" in result:
        print(f"latency_p50_ms {result['latency_p50_ms']}")
    if "latency_p95_ms" in result:
        print(f"latency_p95_ms {result['latency_p95_ms']}")
    print(f"mlflow_run_id {result.get('mlflow_run_id')}")
    print("dashboard http://localhost:8501")
    return 0
