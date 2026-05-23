from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional, Set

from agentic_platform.contracts.audit import canonical_action_for
from agentic_platform.contracts.enums import (
    Environment,
    EvaluationMarker,
    ProcessingState,
    ReviewStatus,
    RiskLevel,
    WriteActionState,
)
from agentic_platform.contracts.namespace import validate_namespace
from agentic_platform.contracts.state_machines import (
    transition_evaluation_marker,
    transition_processing_state,
    transition_review_status,
    transition_write_action_state,
)
from agentic_platform.storage.models import (
    AIOutput,
    AuditEvent,
    DocumentChunk,
    DocumentRecord,
    EvaluationCandidate,
    ModelCallRecord,
    OutputEvidenceLink,
    ReviewRecord,
    StateTransition,
    WriteActionRecord,
    WorkflowRun,
)


class InMemoryPlatformStore:
    """Local Supabase-shaped store for tests and the Phase 1 demo."""

    def __init__(self) -> None:
        self.workflow_runs: Dict[str, WorkflowRun] = {}
        self.documents: Dict[str, DocumentRecord] = {}
        self.document_chunks: Dict[str, DocumentChunk] = {}
        self.model_calls: Dict[str, ModelCallRecord] = {}
        self.ai_outputs: Dict[str, AIOutput] = {}
        self.output_evidence_links: List[OutputEvidenceLink] = []
        self.review_records: List[ReviewRecord] = []
        self.write_action_records: Dict[str, WriteActionRecord] = {}
        self.evaluation_candidates: List[EvaluationCandidate] = []
        self.workflow_state_transitions: List[StateTransition] = []
        self.audit_events: List[AuditEvent] = []
        self.approved_model_policies: Set[str] = set()
        self._counter = 0

    def next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def create_workflow_run(
        self,
        *,
        app_namespace: str,
        environment: Environment,
        profile_id: str,
        profile_version: str,
        prompt_version: str,
        risk_level: RiskLevel,
        policy_version: str,
        uploader_id: str,
        business_owner: str,
        technical_owner: str,
        snapshots: Optional[Dict[str, Any]] = None,
    ) -> WorkflowRun:
        validate_namespace(app_namespace)
        run = WorkflowRun(
            workflow_run_id=self.next_id("run"),
            app_namespace=app_namespace,
            environment=environment,
            profile_id=profile_id,
            profile_version=profile_version,
            prompt_version=prompt_version,
            risk_level=risk_level,
            policy_version=policy_version,
            uploader_id=uploader_id,
            business_owner=business_owner,
            technical_owner=technical_owner,
            trace_id=self.next_id("trace"),
            snapshots=snapshots or {},
        )
        self.workflow_runs[run.workflow_run_id] = run
        self.record_transition(run.workflow_run_id, uploader_id, "processing_state", "", run.processing_state.value, environment)
        return run

    def add_document(self, run: WorkflowRun, filename: str, content_type: str, content: bytes) -> DocumentRecord:
        document_id = self.next_id("doc")
        record = DocumentRecord(
            document_id=document_id,
            workflow_run_id=run.workflow_run_id,
            environment=run.environment,
            uploader_id=run.uploader_id,
            filename=filename,
            content_type=content_type,
            file_size=len(content),
            storage_reference=f"supabase://workflow-documents/{run.environment.value}/{run.app_namespace}/{run.workflow_run_id}/documents/{document_id}/{filename}",
        )
        self.documents[document_id] = record
        self.emit_audit(
            domain_action="document.uploaded",
            actor_id=run.uploader_id,
            environment=run.environment,
            app_namespace=run.app_namespace,
            asset_namespace=run.app_namespace,
            workflow_run_id=run.workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"document_id": document_id},
        )
        return record

    def add_chunk(self, document: DocumentRecord, text: str, order: int) -> DocumentChunk:
        chunk_id = f"{document.workflow_run_id}:{document.document_id}:chunk:{order:04d}"
        chunk = DocumentChunk(
            chunk_id=chunk_id,
            document_id=document.document_id,
            workflow_run_id=document.workflow_run_id,
            chunk_order=order,
            extracted_text=text,
            text_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        )
        self.document_chunks[chunk_id] = chunk
        return chunk

    def update_processing_state(self, workflow_run_id: str, actor_id: str, next_state: ProcessingState) -> None:
        run = self.workflow_runs[workflow_run_id]
        previous = run.processing_state
        run.processing_state = transition_processing_state(previous, next_state)
        self.record_transition(workflow_run_id, actor_id, "processing_state", previous.value, next_state.value, run.environment)

    def update_review_status(self, workflow_run_id: str, actor_id: str, next_status: ReviewStatus, comment: Optional[str] = None) -> ReviewRecord:
        run = self.workflow_runs[workflow_run_id]
        previous = run.review_status
        run.review_status = transition_review_status(previous, next_status)
        run.review_version += 1
        self.record_transition(workflow_run_id, actor_id, "review_status", previous.value, next_status.value, run.environment)
        review = ReviewRecord(
            review_id=self.next_id("review"),
            workflow_run_id=workflow_run_id,
            reviewer_id=actor_id,
            decision=next_status.value,
            previous_state=previous,
            next_state=next_status,
            comment=comment,
            trace_id=run.trace_id,
            review_version=run.review_version,
        )
        self.review_records.append(review)
        self.emit_audit(
            domain_action=f"human_review.{next_status.value}" if next_status != ReviewStatus.CORRECTION_REQUESTED else "human_review.correction_requested",
            actor_id=actor_id,
            environment=run.environment,
            app_namespace=run.app_namespace,
            asset_namespace=run.app_namespace,
            workflow_run_id=workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"review_id": review.review_id, "comment": comment},
        )
        return review

    def comment_on_review(self, workflow_run_id: str, actor_id: str, comment: str) -> ReviewRecord:
        run = self.workflow_runs[workflow_run_id]
        run.review_version += 1
        review = ReviewRecord(
            review_id=self.next_id("review"),
            workflow_run_id=workflow_run_id,
            reviewer_id=actor_id,
            decision="commented",
            previous_state=run.review_status,
            next_state=run.review_status,
            comment=comment,
            trace_id=run.trace_id,
            review_version=run.review_version,
        )
        self.review_records.append(review)
        self.emit_audit(
            domain_action="human_review.commented",
            actor_id=actor_id,
            environment=run.environment,
            app_namespace=run.app_namespace,
            asset_namespace=run.app_namespace,
            workflow_run_id=workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"review_id": review.review_id, "comment": comment},
        )
        return review

    def get_review_token(self, workflow_run_id: str) -> int:
        return self.workflow_runs[workflow_run_id].review_version

    def mark_evaluation_candidate(self, workflow_run_id: str, actor_id: str, output_id: str) -> EvaluationCandidate:
        run = self.workflow_runs[workflow_run_id]
        previous = run.evaluation_marker
        run.evaluation_marker = transition_evaluation_marker(previous, EvaluationMarker.CANDIDATE)
        self.record_transition(workflow_run_id, actor_id, "evaluation_marker", previous.value, run.evaluation_marker.value, run.environment)
        candidate = EvaluationCandidate(self.next_id("eval_candidate"), workflow_run_id, output_id, actor_id, run.evaluation_marker)
        self.evaluation_candidates.append(candidate)
        self.emit_audit(
            domain_action="evaluation.example_marked",
            actor_id=actor_id,
            environment=run.environment,
            app_namespace=run.app_namespace,
            asset_namespace=run.app_namespace,
            workflow_run_id=workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"candidate_id": candidate.candidate_id},
        )
        return candidate

    def record_model_call(self, record: ModelCallRecord) -> None:
        self.model_calls[record.model_call_id] = record

    def record_ai_output(self, output: AIOutput) -> None:
        self.ai_outputs[output.output_id] = output

    def record_evidence_link(self, link: OutputEvidenceLink) -> None:
        self.output_evidence_links.append(link)

    def record_transition(self, workflow_run_id: str, actor_id: str, field_name: str, previous_value: str, next_value: str, environment: Environment) -> None:
        self.workflow_state_transitions.append(StateTransition(workflow_run_id, actor_id, field_name, previous_value, next_value, environment))

    def create_write_action(
        self,
        *,
        workflow_run_id: str,
        app_namespace: str,
        tool_namespace: str,
        target_system: str,
        payload_reference: str,
        expected_effect: str,
        proposer_actor_id: str,
    ) -> WriteActionRecord:
        run = self.workflow_runs[workflow_run_id]
        record = WriteActionRecord(
            write_action_id=self.next_id("write_action"),
            workflow_run_id=workflow_run_id,
            app_namespace=app_namespace,
            tool_namespace=tool_namespace,
            environment=run.environment,
            risk_level=run.risk_level,
            target_system=target_system,
            payload_reference=payload_reference,
            expected_effect=expected_effect,
            proposer_actor_id=proposer_actor_id,
            trace_id=run.trace_id,
            policy_version=run.policy_version,
        )
        self.write_action_records[record.write_action_id] = record
        self.emit_audit(
            domain_action="write_action.proposed",
            actor_id=proposer_actor_id,
            environment=run.environment,
            app_namespace=app_namespace,
            asset_namespace=tool_namespace,
            workflow_run_id=workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"write_action_id": record.write_action_id, "target_system": target_system},
        )
        return record

    def transition_write_action(
        self,
        *,
        write_action_id: str,
        actor_id: str,
        next_state: WriteActionState,
        comment: Optional[str] = None,
    ) -> WriteActionRecord:
        record = self.write_action_records[write_action_id]
        previous = record.state
        record.state = transition_write_action_state(previous, next_state)
        record.review_token += 1
        if actor_id:
            record.reviewer_actor_id = actor_id
        record.decision_comment = comment
        action_map = {
            WriteActionState.CONFIRMATION_REQUIRED: "write_action.confirmation_required",
            WriteActionState.CONFIRMED: "write_action.confirmed",
            WriteActionState.REJECTED: "write_action.rejected",
            WriteActionState.EXPIRED: "write_action.expired",
            WriteActionState.EXECUTED: "write_action.executed",
            WriteActionState.EXECUTION_FAILED: "write_action.execution_failed",
        }
        domain_action = action_map.get(next_state)
        if domain_action:
            self.emit_audit(
                domain_action=domain_action,
                actor_id=actor_id,
                environment=record.environment,
                app_namespace=record.app_namespace,
                asset_namespace=record.tool_namespace,
                workflow_run_id=record.workflow_run_id,
                trace_id=record.trace_id,
                risk_level=record.risk_level,
                policy_version=record.policy_version,
                outcome="success",
                metadata={"write_action_id": write_action_id, "comment": comment},
            )
        return record

    def get_write_action_token(self, write_action_id: str) -> int:
        return self.write_action_records[write_action_id].review_token

    def emit_audit(
        self,
        *,
        domain_action: str,
        actor_id: str,
        environment: Environment,
        app_namespace: Optional[str],
        asset_namespace: str,
        outcome: str,
        metadata: Dict[str, Any],
        workflow_run_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        risk_level: Optional[RiskLevel] = None,
        policy_version: Optional[str] = None,
    ) -> AuditEvent:
        event_type, action = canonical_action_for(domain_action)
        metadata = dict(metadata)
        metadata["action"] = action
        event = AuditEvent(
            event_id=self.next_id("evt"),
            event_type=event_type,
            actor_id=actor_id,
            environment=environment,
            app_namespace=app_namespace,
            asset_namespace=asset_namespace,
            action=action,
            outcome=outcome,
            workflow_run_id=workflow_run_id,
            trace_id=trace_id,
            risk_level=risk_level,
            policy_version=policy_version,
            metadata=metadata,
        )
        self.audit_events.append(event)
        return event
