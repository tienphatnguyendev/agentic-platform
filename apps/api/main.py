from __future__ import annotations

import os
from inspect import isawaitable
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from starlette.responses import JSONResponse, Response

from apps.api.schemas import (
    ActionDecisionRequest,
    CreateRunRequest,
    EvalCandidateRequest,
    ExecuteMessageRequest,
    FeedbackRequest,
    StartEvaluationRequest,
)
from apps.api.services.actions import ActionDecisionService
from apps.api.services.dashboard import DashboardService
from apps.api.services.evaluations import EvaluationService
from apps.api.services.feedback import FeedbackService
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
from apps.api.services.registration import RegistrationService
from apps.api.services.runs import RunService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


REQUESTS = Counter("platform_api_requests_total", "Platform API requests", ["endpoint"])

app = FastAPI(title="Agentic Platform API", version="0.1.0")
REPO_ROOT = Path(__file__).resolve().parents[2]


def _configured(value: str | None) -> str:
    return "configured" if value else "missing"


def platform_store() -> SupabasePlatformStore:
    return SupabasePlatformStore.from_env()


def registration_service(store: SupabasePlatformStore = Depends(platform_store)) -> RegistrationService:
    return RegistrationService(store=store, prototypes_root=REPO_ROOT / "prototypes")


def run_service(store: SupabasePlatformStore = Depends(platform_store)) -> RunService:
    return RunService(store=store, prototypes_root=REPO_ROOT / "prototypes")


def evaluation_service(
    store: SupabasePlatformStore = Depends(platform_store),
    runs: RunService = Depends(run_service),
) -> EvaluationService:
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
    return EvaluationService(
        store=store,
        run_service=runs,
        mlflow_adapter=MlflowEvalAdapter(
            tracking_uri=tracking_uri,
            experiment_name="agentic-platform/support_agent",
            judge_route_available=bool(os.getenv("PLATFORM_EVAL_JUDGE_MODEL_ALIAS")),
        ),
        prototypes_root=REPO_ROOT / "prototypes",
    )


def dashboard_service(store: SupabasePlatformStore = Depends(platform_store)) -> DashboardService:
    return DashboardService(store)


def action_decision_service(store: SupabasePlatformStore = Depends(platform_store)) -> ActionDecisionService:
    return ActionDecisionService(store=store)


def feedback_service(store: SupabasePlatformStore = Depends(platform_store)) -> FeedbackService:
    return FeedbackService(store=store)


def _raise_platform_error(error: PlatformError) -> None:
    raise HTTPException(status_code=_platform_error_status(error), detail=error.to_dict()["error"])


def _platform_error_status(error: PlatformError) -> int:
    status = 400
    if error.error_code in {"AUTH_REQUIRED", "AUTH_DENIED", "POLICY_DENIED"}:
        status = 403
    if error.error_code == "NOT_FOUND":
        status = 404
    return status


@app.exception_handler(PlatformError)
async def platform_error_handler(_request: Request, error: PlatformError) -> JSONResponse:
    return JSONResponse(
        status_code=_platform_error_status(error),
        content={"detail": error.to_dict()["error"]},
    )


@app.get("/health")
def health() -> dict[str, str]:
    REQUESTS.labels(endpoint="/health").inc()
    return {"status": "ok", "service": "platform-api"}


@app.get("/ready")
def ready() -> dict[str, object]:
    REQUESTS.labels(endpoint="/ready").inc()
    return {
        "status": "ready",
        "dependencies": {
            "supabase": _configured(os.getenv("SUPABASE_URL")),
            "litellm": _configured(os.getenv("LITELLM_PROXY_URL")),
            "mlflow": _configured(os.getenv("MLFLOW_TRACKING_URI")),
        },
    }


@app.get("/config/public")
def public_config() -> dict[str, object]:
    REQUESTS.labels(endpoint="/config/public").inc()
    return {
        "environment": os.getenv("AGENTIC_ENVIRONMENT", "dev"),
        "local_urls": {
            "api": os.getenv("PLATFORM_API_URL", "http://localhost:8000"),
            "litellm": os.getenv("LITELLM_PROXY_URL", "http://localhost:4000"),
            "mlflow": os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"),
            "prometheus": os.getenv("PROMETHEUS_URL", "http://localhost:9090"),
            "grafana": os.getenv("GRAFANA_URL", "http://localhost:3000"),
        },
        "seeded": {
            "model_aliases": ["support.fast", "support.cheap", "analysis.strong"],
            "identities": ["local_builder", "local_reviewer", "local_readonly"],
            "connectors": ["prototype-store", "support-kb", "jira", "slack"],
        },
    }


@app.get("/prototypes")
def list_prototypes(service: RegistrationService = Depends(registration_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/prototypes").inc()
    try:
        return {"prototypes": service.list_prototypes()}
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/prototypes/{name}/register")
def register_prototype(name: str, service: RegistrationService = Depends(registration_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/prototypes/register").inc()
    try:
        return service.register(name)
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs")
def create_run(request: CreateRunRequest, service: RunService = Depends(run_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs").inc()
    try:
        return service.create_run(
            prototype_name=request.prototype_name,
            actor_id=request.actor_id,
            session_id=request.session_id,
            prototype_version_id=request.prototype_version_id,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs/{run_id}/messages")
async def execute_run_message(
    run_id: str,
    request: ExecuteMessageRequest,
    service: RunService = Depends(run_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/messages").inc()
    try:
        result = service.execute_message(run_id, request.message)
        if isawaitable(result):
            return await result
        return result
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.get("/runs/{run_id}")
def read_run(run_id: str, service: RunService = Depends(run_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/read").inc()
    try:
        return service.read_run(run_id)
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/service-actions/{action_id}/decisions")
def decide_service_action(
    action_id: str,
    request: ActionDecisionRequest,
    service: ActionDecisionService = Depends(action_decision_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/service-actions/decisions").inc()
    try:
        return service.decide(
            action_id=action_id,
            reviewer_actor_id=request.reviewer_actor_id,
            decision=request.decision,
            reason=request.reason,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs/{run_id}/feedback")
def record_run_feedback(
    run_id: str,
    request: FeedbackRequest,
    service: FeedbackService = Depends(feedback_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/feedback").inc()
    try:
        return service.record_feedback(
            run_id=run_id,
            actor_id=request.actor_id,
            message_id=request.message_id,
            rating=request.rating,
            comment=request.comment,
            is_eval_candidate=request.is_eval_candidate,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs/{run_id}/eval-candidates")
def mark_eval_candidate(
    run_id: str,
    request: EvalCandidateRequest,
    service: FeedbackService = Depends(feedback_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/eval-candidates").inc()
    try:
        return service.mark_eval_candidate(
            run_id=run_id,
            actor_id=request.actor_id,
            message_id=request.message_id,
            feedback_event_id=request.feedback_event_id,
            reason=request.reason,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/evaluations/{prototype_name}/runs")
async def start_evaluation(
    prototype_name: str,
    request: StartEvaluationRequest,
    service: EvaluationService = Depends(evaluation_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/evaluations/runs").inc()
    try:
        return await service.run_evaluation(
            prototype_name=prototype_name,
            actor_id=request.actor_id,
            case_ids=request.case_ids,
            include_eval_candidates=request.include_eval_candidates,
            judge_mode=JudgeMode(request.judge_mode),
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.get("/evaluations/{evaluation_run_id}")
def read_evaluation(
    evaluation_run_id: str,
    service: EvaluationService = Depends(evaluation_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/evaluations/read").inc()
    try:
        return service.read_evaluation(evaluation_run_id)
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.get("/dashboard/summary")
def dashboard_summary(
    prototype_name: str | None = None,
    service: DashboardService = Depends(dashboard_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/dashboard/summary").inc()
    return service.summary(prototype_name=prototype_name)


@app.get("/dashboard/runs")
def dashboard_runs(
    prototype_name: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    service: DashboardService = Depends(dashboard_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/dashboard/runs").inc()
    return {"runs": service.recent_runs(prototype_name=prototype_name, limit=limit)}


@app.get("/dashboard/errors")
def dashboard_errors(
    prototype_name: str | None = None,
    service: DashboardService = Depends(dashboard_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/dashboard/errors").inc()
    return {"errors": service.errors(prototype_name=prototype_name)}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
