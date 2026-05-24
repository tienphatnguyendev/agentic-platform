from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional

from agentic_platform.gateway.providers import ModelProvider, MockModelProvider
from agentic_platform.observability.mlflow_adapter import NoOpTraceRecorder, TraceRecorder
from agentic_platform.contracts.enums import Environment, RiskLevel
from agentic_platform.storage.memory import InMemoryPlatformStore
from agentic_platform.storage.models import ModelCallRecord


class PolicyDecision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_HUMAN_CONFIRMATION = "require_human_confirmation"
    REQUIRE_POLICY_APPROVAL = "require_policy_approval"


@dataclass(frozen=True)
class ModelCallRequest:
    actor_id: str
    app_namespace: str
    environment: Environment
    workflow_run_id: str
    trace_id: str
    prompt_version_namespace: str
    model_route_namespace: str
    risk_level: RiskLevel
    input_ref: str
    output_schema_ref: str


@dataclass(frozen=True)
class GatewayResponse:
    decision: PolicyDecision
    workflow_run_id: str
    trace_id: str
    audit_event_id: str
    reason_code: Optional[str] = None
    model_response_ref: Optional[str] = None
    mlflow_trace_ref: Optional[str] = None
    metadata: Optional[Dict[str, object]] = None


class GatewayService:
    def __init__(
        self,
        store: InMemoryPlatformStore,
        model_provider: Optional[ModelProvider] = None,
        trace_recorder: Optional[TraceRecorder] = None,
    ) -> None:
        self.store = store
        self.model_provider = model_provider or MockModelProvider()
        self.trace_recorder = trace_recorder or NoOpTraceRecorder()

    def approve_model_policy(self, app_namespace: str, environment: Environment, prompt_version: str, model_route: str, policy_version: str) -> None:
        self.store.approved_model_policies.add(self._policy_key(app_namespace, environment, prompt_version, model_route, policy_version))

    def call_model(self, request: ModelCallRequest) -> GatewayResponse:
        policy_key = self._policy_key(
            request.app_namespace,
            request.environment,
            request.prompt_version_namespace,
            request.model_route_namespace,
            self._policy_version_for(request.workflow_run_id),
        )
        if request.environment == Environment.INTERNAL_PRODUCTION and policy_key not in self.store.approved_model_policies:
            event = self.store.emit_audit(
                domain_action="policy.denied",
                actor_id=request.actor_id,
                environment=request.environment,
                app_namespace=request.app_namespace,
                asset_namespace=request.model_route_namespace,
                workflow_run_id=request.workflow_run_id,
                trace_id=request.trace_id,
                risk_level=request.risk_level,
                policy_version=self._policy_version_for(request.workflow_run_id),
                outcome="deny",
                metadata={"reason_code": "POLICY_NOT_APPROVED"},
            )
            return GatewayResponse(
                decision=PolicyDecision.DENY,
                reason_code="POLICY_NOT_APPROVED",
                workflow_run_id=request.workflow_run_id,
                trace_id=request.trace_id,
                audit_event_id=event.event_id,
            )

        model_call_id = self.store.next_id("model_call")
        model_response_ref = f"supabase://outputs/{self.store.next_id('output_ref')}"
        provider_result = self.model_provider.generate(
            prompt_ref=request.prompt_version_namespace,
            input_ref=request.input_ref,
            trace_id=request.trace_id,
        )
        mlflow_trace_ref = self.trace_recorder.record_model_call(
            trace_id=request.trace_id,
            prompt_version_namespace=request.prompt_version_namespace,
            model_route_namespace=request.model_route_namespace,
            metadata=provider_result.metadata,
        )
        self.store.record_model_call(
            ModelCallRecord(
                model_call_id=model_call_id,
                workflow_run_id=request.workflow_run_id,
                trace_id=request.trace_id,
                prompt_version_namespace=request.prompt_version_namespace,
                model_route_namespace=request.model_route_namespace,
                decision_outcome=PolicyDecision.ALLOW.value,
                status=provider_result.status,
                mlflow_trace_uri=mlflow_trace_ref,
                metadata=dict(provider_result.metadata),
            )
        )
        event = self.store.emit_audit(
            domain_action="model.called",
            actor_id=request.actor_id,
            environment=request.environment,
            app_namespace=request.app_namespace,
            asset_namespace=request.model_route_namespace,
            workflow_run_id=request.workflow_run_id,
            trace_id=request.trace_id,
            risk_level=request.risk_level,
            policy_version=self._policy_version_for(request.workflow_run_id),
            outcome="success",
            metadata={"model_call_id": model_call_id},
        )
        return GatewayResponse(
            decision=PolicyDecision.ALLOW,
            workflow_run_id=request.workflow_run_id,
            trace_id=request.trace_id,
            audit_event_id=event.event_id,
            model_response_ref=model_response_ref,
            mlflow_trace_ref=mlflow_trace_ref,
            metadata={"model_call_id": model_call_id, **provider_result.metadata},
        )

    def _policy_version_for(self, workflow_run_id: str) -> str:
        run = self.store.workflow_runs.get(workflow_run_id)
        return run.policy_version if run else "unknown"

    @staticmethod
    def _policy_key(app_namespace: str, environment: Environment, prompt_version: str, model_route: str, policy_version: str) -> str:
        return f"{app_namespace}|{environment.value}|{prompt_version}|{model_route}|{policy_version}"
