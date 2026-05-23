from enum import Enum


class StrEnum(str, Enum):
    def __str__(self) -> str:
        return self.value


class Environment(StrEnum):
    DEV = "dev"
    STAGING_UAT = "staging_uat"
    INTERNAL_PRODUCTION = "internal_production"


class ProcessingState(StrEnum):
    UPLOADED = "uploaded"
    TEXT_EXTRACTED = "text_extracted"
    CHUNKED = "chunked"
    AI_REVIEW_COMPLETED = "ai_review_completed"
    VALIDATION_FAILED = "validation_failed"
    PROCESSING_FAILED = "processing_failed"
    ARCHIVED = "archived"


class ReviewStatus(StrEnum):
    NOT_REQUIRED = "not_required"
    PENDING_HUMAN_REVIEW = "pending_human_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    CORRECTION_REQUESTED = "correction_requested"
    CORRECTED = "corrected"
    ARCHIVED = "archived"


class EvaluationMarker(StrEnum):
    NOT_MARKED = "not_marked"
    CANDIDATE = "candidate"
    ACCEPTED_TO_DATASET = "accepted_to_dataset"
    REJECTED_FOR_DATASET = "rejected_for_dataset"


class WriteActionState(StrEnum):
    PROPOSED = "write_action_proposed"
    CONFIRMATION_REQUIRED = "write_action_confirmation_required"
    CONFIRMED = "write_action_confirmed"
    REJECTED = "write_action_rejected"
    EXPIRED = "write_action_expired"
    EXECUTION_FAILED = "write_action_execution_failed"
    EXECUTED = "write_action_executed"


class AssetLifecycleState(StrEnum):
    DRAFT = "draft"
    READY_FOR_UAT = "ready_for_uat"
    APPROVED_FOR_PRODUCTION = "approved_for_production"
    DEPRECATED = "deprecated"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Permission(StrEnum):
    BROWSE = "Browse"
    USE_APP = "Use App"
    USE_MODEL_ROUTE = "Use Model Route"
    EXECUTE_TOOL = "Execute Tool"
    REVIEW_OUTPUT = "Review Output"
    CONFIRM_WRITE_ACTION = "Confirm Write Action"
    APPROVE_RISK = "Approve Risk"
    EDIT = "Edit"
    APPROVE_RELEASE = "Approve Release"
    ADMIN = "Admin"
