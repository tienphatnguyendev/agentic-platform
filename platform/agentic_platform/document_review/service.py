from dataclasses import dataclass
from typing import List

from agentic_platform.contracts.enums import Environment, ProcessingState, ReviewStatus, RiskLevel
from agentic_platform.dashboard.metrics import DashboardMetrics, compute_dashboard_metrics
from agentic_platform.document_review.output_schema import validate_document_review_output
from agentic_platform.document_review.profiles import SAMPLE_PROFILES
from agentic_platform.gateway.service import GatewayService, ModelCallRequest, PolicyDecision
from agentic_platform.storage.memory import InMemoryPlatformStore
from agentic_platform.storage.models import AIOutput, OutputEvidenceLink, WorkflowRun


MAX_UPLOAD_BYTES = 50 * 1024 * 1024
APP_PROMPT_NAMESPACE = "fund_ops.investor_onboarding.subscription_doc_prompt_v1"
MODEL_ROUTE_NAMESPACE = "fund_ops.investor_onboarding.claude_route"
OUTPUT_SCHEMA_REF = "schema://document_review_output_v1"


@dataclass(frozen=True)
class DocumentReviewResult:
    workflow_run_id: str
    output_id: str
    processing_state: ProcessingState


class DocumentReviewService:
    def __init__(self, store: InMemoryPlatformStore, gateway: GatewayService) -> None:
        self.store = store
        self.gateway = gateway

    def run_review(
        self,
        *,
        actor_id: str,
        app_namespace: str,
        environment: Environment,
        profile_id: str,
        filename: str,
        content_type: str,
        content: bytes,
    ) -> DocumentReviewResult:
        profile = self._validate_input(environment, profile_id, content_type, content)
        run = self.store.create_workflow_run(
            app_namespace=app_namespace,
            environment=environment,
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
            prompt_version="prompt_v1",
            risk_level=profile.risk_default,
            policy_version="policy_v1",
            uploader_id=actor_id,
            business_owner="business_owner",
            technical_owner="technical_owner",
            snapshots={"profile": profile.config_snapshot, "risk": {"risk_level": profile.risk_default.value}},
        )
        document = self.store.add_document(run, filename, content_type, content)
        text = self._extract_text(content)
        self.store.update_processing_state(run.workflow_run_id, actor_id, ProcessingState.TEXT_EXTRACTED)
        chunks = self._chunk_text(document.document_id, run.workflow_run_id, text)
        for index, chunk_text in enumerate(chunks, start=1):
            self.store.add_chunk(document, chunk_text, index)
        self.store.update_processing_state(run.workflow_run_id, actor_id, ProcessingState.CHUNKED)

        gateway_response = self.gateway.call_model(
            ModelCallRequest(
                actor_id=actor_id,
                app_namespace=app_namespace,
                environment=environment,
                workflow_run_id=run.workflow_run_id,
                trace_id=run.trace_id,
                prompt_version_namespace=APP_PROMPT_NAMESPACE,
                model_route_namespace=MODEL_ROUTE_NAMESPACE,
                risk_level=profile.risk_default,
                input_ref=document.storage_reference,
                output_schema_ref=OUTPUT_SCHEMA_REF,
            )
        )
        if gateway_response.decision != PolicyDecision.ALLOW:
            self.store.update_processing_state(run.workflow_run_id, actor_id, ProcessingState.PROCESSING_FAILED)
            raise RuntimeError(gateway_response.reason_code or "GATEWAY_DENIED")

        output = self._mock_structured_output(run, gateway_response.metadata["model_call_id"], list(self.store.document_chunks.keys()))
        validation_errors = validate_document_review_output(output, self.store.document_chunks.keys())
        output_id = output["output_id"]
        self.store.record_ai_output(
            AIOutput(
                output_id=output_id,
                workflow_run_id=run.workflow_run_id,
                model_call_id=gateway_response.metadata["model_call_id"],
                schema_version="document_review_output_v1",
                validation_status="invalid" if validation_errors else "valid",
                output=output,
                validation_errors=validation_errors,
            )
        )
        if validation_errors:
            self.store.update_processing_state(run.workflow_run_id, actor_id, ProcessingState.VALIDATION_FAILED)
            raise ValueError(f"Structured output failed validation: {validation_errors}")

        self._record_evidence_links(output_id, run.workflow_run_id, output)
        self.store.update_processing_state(run.workflow_run_id, actor_id, ProcessingState.AI_REVIEW_COMPLETED)
        return DocumentReviewResult(run.workflow_run_id, output_id, self.store.workflow_runs[run.workflow_run_id].processing_state)

    def approve_output(self, workflow_run_id: str, reviewer_id: str, comment: str = "") -> None:
        self.store.update_review_status(workflow_run_id, reviewer_id, ReviewStatus.APPROVED, comment)

    def reject_output(self, workflow_run_id: str, reviewer_id: str, reason: str) -> None:
        if not reason:
            raise ValueError("rejection reason is required")
        self.store.update_review_status(workflow_run_id, reviewer_id, ReviewStatus.REJECTED, reason)

    def request_correction(self, workflow_run_id: str, reviewer_id: str, comment: str) -> None:
        self.store.update_review_status(workflow_run_id, reviewer_id, ReviewStatus.CORRECTION_REQUESTED, comment)

    def submit_correction(self, workflow_run_id: str, reviewer_id: str, comment: str) -> None:
        self.store.update_review_status(workflow_run_id, reviewer_id, ReviewStatus.CORRECTED, comment)

    def comment_on_output(self, workflow_run_id: str, reviewer_id: str, comment: str) -> None:
        self.store.comment_on_review(workflow_run_id, reviewer_id, comment)

    def mark_evaluation_candidate(self, workflow_run_id: str, reviewer_id: str) -> None:
        output = next(item for item in self.store.ai_outputs.values() if item.workflow_run_id == workflow_run_id)
        self.store.mark_evaluation_candidate(workflow_run_id, reviewer_id, output.output_id)

    def dashboard_metrics(self, environment: Environment) -> DashboardMetrics:
        return compute_dashboard_metrics(self.store, environment)

    def _validate_input(self, environment: Environment, profile_id: str, content_type: str, content: bytes):
        if profile_id not in SAMPLE_PROFILES:
            raise ValueError("unknown review profile")
        profile = SAMPLE_PROFILES[profile_id]
        if environment not in profile.allowed_environments:
            raise ValueError("profile not allowed in environment")
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("document exceeds 50 MB")
        normalized_type = content_type.lower().lstrip(".")
        if normalized_type not in profile.allowed_file_types:
            raise ValueError("unsupported content type")
        return profile

    @staticmethod
    def _extract_text(content: bytes) -> str:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("text extraction failed") from exc
        if not text.strip():
            raise ValueError("text extraction failed")
        return text

    @staticmethod
    def _chunk_text(document_id: str, workflow_run_id: str, text: str) -> List[str]:
        del document_id, workflow_run_id
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return lines or [text.strip()]

    def _mock_structured_output(self, run: WorkflowRun, model_call_id: str, chunk_ids: List[str]) -> dict:
        evidence = [chunk_id for chunk_id in chunk_ids if chunk_id.startswith(run.workflow_run_id)]
        first_chunk = evidence[0]
        return {
            "output_id": self.store.next_id("output"),
            "schema_version": "document_review_output_v1",
            "workflow_run_id": run.workflow_run_id,
            "trace_id": run.trace_id,
            "model_call_id": model_call_id,
            "summary": {"text": "Mock document review summary.", "evidence_chunk_ids": [first_chunk]},
            "extracted_fields": [
                {"field_id": "signature_status", "field_name": "Signature Status", "value": "missing", "confidence": 0.82, "evidence_chunk_ids": [first_chunk], "notes": "Demo extraction"}
            ],
            "findings": [
                {"finding_id": "finding_1", "category_id": "missing_signature", "category": "Missing Signature", "severity": "medium", "description": "Signature appears to be missing.", "evidence_chunk_ids": [first_chunk]}
            ],
            "missing_items": [{"item_id": "signature", "item_name": "Signature", "description": "Required signature missing.", "required": True}],
            "risk_flags": [
                {"risk_flag_id": "risk_1", "risk_rule_id": "signature_required", "risk_type": "operational", "severity": "medium", "rationale": "Missing signature requires review.", "evidence_chunk_ids": [first_chunk]}
            ],
            "recommendation": {"recommendation_id": "rec_1", "decision": "needs_review", "rationale": "Reviewer should confirm missing signature.", "evidence_chunk_ids": [first_chunk]},
            "confidence": 0.82,
            "evidence_chunk_ids": [first_chunk],
            "review_status": ReviewStatus.PENDING_HUMAN_REVIEW.value,
        }

    def _record_evidence_links(self, output_id: str, workflow_run_id: str, output: dict) -> None:
        for chunk_id in output.get("summary", {}).get("evidence_chunk_ids", []):
            self.store.record_evidence_link(OutputEvidenceLink(output_id, workflow_run_id, "summary", "summary", chunk_id))
        for field in output.get("extracted_fields", []):
            for chunk_id in field.get("evidence_chunk_ids", []):
                self.store.record_evidence_link(OutputEvidenceLink(output_id, workflow_run_id, "extracted_fields", field["field_id"], chunk_id))
        for finding in output.get("findings", []):
            for chunk_id in finding.get("evidence_chunk_ids", []):
                self.store.record_evidence_link(OutputEvidenceLink(output_id, workflow_run_id, "findings", finding["finding_id"], chunk_id))
        for flag in output.get("risk_flags", []):
            for chunk_id in flag.get("evidence_chunk_ids", []):
                self.store.record_evidence_link(OutputEvidenceLink(output_id, workflow_run_id, "risk_flags", flag["risk_flag_id"], chunk_id))
        for chunk_id in output.get("recommendation", {}).get("evidence_chunk_ids", []):
            self.store.record_evidence_link(OutputEvidenceLink(output_id, workflow_run_id, "recommendation", output["recommendation"]["recommendation_id"], chunk_id))
