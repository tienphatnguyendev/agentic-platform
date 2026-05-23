from typing import Any, Dict, Tuple

from agentic_platform.contracts.namespace import validate_namespace


DOMAIN_ACTIONS: Dict[str, Tuple[str, str]] = {
    "app.configuration_changed": ("app.updated", "configuration_changed"),
    "review_profile.created": ("app.updated", "review_profile.created"),
    "review_profile.updated": ("app.updated", "review_profile.updated"),
    "document.uploaded": ("document.updated", "uploaded"),
    "document.upload_validation_failed": ("document.updated", "upload_validation_failed"),
    "document.text_extraction_completed": ("document.updated", "text_extraction_completed"),
    "document.text_extraction_failed": ("document.updated", "text_extraction_failed"),
    "document.chunking_completed": ("document.updated", "chunking_completed"),
    "document.chunking_failed": ("document.updated", "chunking_failed"),
    "document.retrieved": ("document.retrieved", "chunk_retrieved"),
    "output.generated": ("output.generated", "generated"),
    "output.generation_failed": ("output.generated", "generation_failed"),
    "output.validation_failed": ("output.generated", "validation_failed"),
    "human_review.approved": ("human_review.updated", "approved"),
    "human_review.rejected": ("human_review.updated", "rejected"),
    "human_review.correction_requested": ("human_review.updated", "correction_requested"),
    "human_review.corrected": ("human_review.updated", "corrected"),
    "human_review.commented": ("human_review.updated", "commented"),
    "evaluation.example_marked": ("evaluation.example_marked", "marked"),
    "model.called": ("model.called", "called"),
    "model.failed": ("model.called", "failed"),
    "mcp_tool.called": ("mcp_tool.called", "called"),
    "mcp_tool.denied": ("mcp_tool.called", "denied"),
    "mcp_tool.failed": ("mcp_tool.called", "failed"),
    "policy.denied": ("policy.updated", "denied"),
    "policy.requires_human_confirmation": ("policy.updated", "requires_human_confirmation"),
    "write_action.proposed": ("write_action.updated", "proposed"),
    "write_action.confirmation_required": ("write_action.updated", "confirmation_required"),
    "write_action.confirmed": ("write_action.updated", "confirmed"),
    "write_action.rejected": ("write_action.updated", "rejected"),
    "write_action.expired": ("write_action.updated", "expired"),
    "write_action.executed": ("write_action.updated", "executed"),
    "write_action.execution_failed": ("write_action.updated", "execution_failed"),
}


def canonical_action_for(domain_name: str) -> Tuple[str, str]:
    try:
        return DOMAIN_ACTIONS[domain_name]
    except KeyError as exc:
        raise ValueError(f"Unknown audit domain action: {domain_name}") from exc


def validate_audit_event(event: Dict[str, Any]) -> Dict[str, Any]:
    required = ["event_id", "event_type", "actor_id", "environment", "asset_namespace", "action", "outcome", "metadata"]
    missing = [field for field in required if field not in event or event[field] in (None, "")]
    if missing:
        raise ValueError(f"Audit event missing required fields: {', '.join(missing)}")
    validate_namespace(event["asset_namespace"])
    metadata = event.get("metadata") or {}
    if metadata.get("action") != event["action"]:
        raise ValueError("metadata.action must match the audit event action")
    return event
