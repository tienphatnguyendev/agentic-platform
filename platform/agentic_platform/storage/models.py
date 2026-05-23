from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from agentic_platform.contracts.enums import (
    Environment,
    EvaluationMarker,
    ProcessingState,
    ReviewStatus,
    RiskLevel,
    WriteActionState,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AuditEvent:
    event_id: str
    event_type: str
    actor_id: str
    environment: Environment
    asset_namespace: str
    action: str
    outcome: str
    metadata: Dict[str, Any]
    app_namespace: Optional[str] = None
    workflow_run_id: Optional[str] = None
    trace_id: Optional[str] = None
    risk_level: Optional[RiskLevel] = None
    policy_version: Optional[str] = None
    created_at: str = field(default_factory=utc_now)


@dataclass
class WorkflowRun:
    workflow_run_id: str
    app_namespace: str
    environment: Environment
    profile_id: str
    profile_version: str
    prompt_version: str
    risk_level: RiskLevel
    policy_version: str
    uploader_id: str
    business_owner: str
    technical_owner: str
    trace_id: str
    processing_state: ProcessingState = ProcessingState.UPLOADED
    review_status: ReviewStatus = ReviewStatus.PENDING_HUMAN_REVIEW
    evaluation_marker: EvaluationMarker = EvaluationMarker.NOT_MARKED
    review_version: int = 0
    failure_summary: Optional[str] = None
    snapshots: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)


@dataclass
class DocumentRecord:
    document_id: str
    workflow_run_id: str
    environment: Environment
    uploader_id: str
    filename: str
    content_type: str
    file_size: int
    storage_reference: str
    extraction_status: str = "pending"
    chunking_status: str = "pending"


@dataclass
class DocumentChunk:
    chunk_id: str
    document_id: str
    workflow_run_id: str
    chunk_order: int
    extracted_text: str
    text_hash: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelCallRecord:
    model_call_id: str
    workflow_run_id: str
    trace_id: str
    prompt_version_namespace: str
    model_route_namespace: str
    decision_outcome: str
    status: str
    mlflow_trace_uri: Optional[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AIOutput:
    output_id: str
    workflow_run_id: str
    model_call_id: str
    schema_version: str
    validation_status: str
    output: Dict[str, Any]
    validation_errors: List[str] = field(default_factory=list)


@dataclass
class OutputEvidenceLink:
    output_id: str
    workflow_run_id: str
    section: str
    item_id: str
    chunk_id: str


@dataclass
class ReviewRecord:
    review_id: str
    workflow_run_id: str
    reviewer_id: str
    decision: str
    previous_state: ReviewStatus
    next_state: ReviewStatus
    comment: Optional[str] = None
    trace_id: Optional[str] = None
    review_version: int = 0


@dataclass
class EvaluationCandidate:
    candidate_id: str
    workflow_run_id: str
    output_id: str
    marked_by: str
    marker: EvaluationMarker


@dataclass
class StateTransition:
    workflow_run_id: str
    actor_id: str
    field_name: str
    previous_value: str
    next_value: str
    environment: Environment
    created_at: str = field(default_factory=utc_now)


@dataclass
class WriteActionRecord:
    write_action_id: str
    workflow_run_id: str
    app_namespace: str
    tool_namespace: str
    environment: Environment
    risk_level: RiskLevel
    target_system: str
    payload_reference: str
    expected_effect: str
    proposer_actor_id: str
    trace_id: str
    policy_version: str
    state: WriteActionState = WriteActionState.PROPOSED
    reviewer_actor_id: Optional[str] = None
    decision_comment: Optional[str] = None
    review_token: int = 0
    created_at: str = field(default_factory=utc_now)
