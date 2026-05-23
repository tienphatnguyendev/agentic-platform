from typing import Dict, Set, TypeVar

from agentic_platform.contracts.enums import EvaluationMarker, ProcessingState, ReviewStatus, WriteActionState

T = TypeVar("T")


PROCESSING_TRANSITIONS: Dict[ProcessingState, Set[ProcessingState]] = {
    ProcessingState.UPLOADED: {ProcessingState.TEXT_EXTRACTED, ProcessingState.PROCESSING_FAILED, ProcessingState.ARCHIVED},
    ProcessingState.TEXT_EXTRACTED: {ProcessingState.CHUNKED, ProcessingState.PROCESSING_FAILED, ProcessingState.ARCHIVED},
    ProcessingState.CHUNKED: {ProcessingState.AI_REVIEW_COMPLETED, ProcessingState.VALIDATION_FAILED, ProcessingState.PROCESSING_FAILED, ProcessingState.ARCHIVED},
    ProcessingState.AI_REVIEW_COMPLETED: {ProcessingState.ARCHIVED},
    ProcessingState.VALIDATION_FAILED: {ProcessingState.ARCHIVED},
    ProcessingState.PROCESSING_FAILED: {ProcessingState.ARCHIVED},
    ProcessingState.ARCHIVED: set(),
}

REVIEW_TRANSITIONS: Dict[ReviewStatus, Set[ReviewStatus]] = {
    ReviewStatus.NOT_REQUIRED: {ReviewStatus.ARCHIVED},
    ReviewStatus.PENDING_HUMAN_REVIEW: {
        ReviewStatus.APPROVED,
        ReviewStatus.REJECTED,
        ReviewStatus.CORRECTION_REQUESTED,
        ReviewStatus.CORRECTED,
        ReviewStatus.ARCHIVED,
    },
    ReviewStatus.CORRECTION_REQUESTED: {ReviewStatus.CORRECTED, ReviewStatus.REJECTED, ReviewStatus.ARCHIVED},
    ReviewStatus.CORRECTED: {ReviewStatus.APPROVED, ReviewStatus.REJECTED, ReviewStatus.ARCHIVED},
    ReviewStatus.APPROVED: {ReviewStatus.ARCHIVED},
    ReviewStatus.REJECTED: {ReviewStatus.ARCHIVED},
    ReviewStatus.ARCHIVED: set(),
}

EVALUATION_MARKER_TRANSITIONS: Dict[EvaluationMarker, Set[EvaluationMarker]] = {
    EvaluationMarker.NOT_MARKED: {EvaluationMarker.CANDIDATE},
    EvaluationMarker.CANDIDATE: {EvaluationMarker.ACCEPTED_TO_DATASET, EvaluationMarker.REJECTED_FOR_DATASET},
    EvaluationMarker.ACCEPTED_TO_DATASET: set(),
    EvaluationMarker.REJECTED_FOR_DATASET: set(),
}

WRITE_ACTION_TRANSITIONS: Dict[WriteActionState, Set[WriteActionState]] = {
    WriteActionState.PROPOSED: {WriteActionState.CONFIRMATION_REQUIRED, WriteActionState.REJECTED, WriteActionState.EXPIRED},
    WriteActionState.CONFIRMATION_REQUIRED: {WriteActionState.CONFIRMED, WriteActionState.REJECTED, WriteActionState.EXPIRED},
    WriteActionState.CONFIRMED: {WriteActionState.EXECUTED, WriteActionState.EXECUTION_FAILED},
    WriteActionState.REJECTED: set(),
    WriteActionState.EXPIRED: set(),
    WriteActionState.EXECUTION_FAILED: set(),
    WriteActionState.EXECUTED: set(),
}


def _transition(current: T, next_value: T, transitions: Dict[T, Set[T]]) -> T:
    if next_value not in transitions[current]:
        raise ValueError(f"Invalid transition from {current} to {next_value}")
    return next_value


def transition_processing_state(current: ProcessingState, next_value: ProcessingState) -> ProcessingState:
    return _transition(current, next_value, PROCESSING_TRANSITIONS)


def transition_review_status(current: ReviewStatus, next_value: ReviewStatus) -> ReviewStatus:
    return _transition(current, next_value, REVIEW_TRANSITIONS)


def transition_evaluation_marker(current: EvaluationMarker, next_value: EvaluationMarker) -> EvaluationMarker:
    return _transition(current, next_value, EVALUATION_MARKER_TRANSITIONS)


def transition_write_action_state(current: WriteActionState, next_value: WriteActionState) -> WriteActionState:
    return _transition(current, next_value, WRITE_ACTION_TRANSITIONS)
