from dataclasses import dataclass
from typing import Iterable, List, Optional

from agentic_platform.contracts.enums import Environment, Permission, ReviewStatus, RiskLevel, WriteActionState
from agentic_platform.governance.permissions import PermissionAssignment
from agentic_platform.storage.memory import InMemoryPlatformStore
from agentic_platform.storage.models import WriteActionRecord, WorkflowRun


class StaleReviewSubmissionError(RuntimeError):
    pass


@dataclass(frozen=True)
class ReviewQueueItem:
    workflow_run_id: str
    app_namespace: str
    environment: Environment
    review_status: ReviewStatus
    risk_level: RiskLevel
    submitter: str
    trace_id: str
    review_token: int


class HumanReviewService:
    def __init__(self, store: InMemoryPlatformStore, permission_assignments: Iterable[PermissionAssignment]) -> None:
        self.store = store
        self.permission_assignments = tuple(permission_assignments)

    def list_output_queue(
        self,
        actor_id: str,
        *,
        environment: Optional[Environment] = None,
        app_namespace: Optional[str] = None,
        statuses: Optional[Iterable[ReviewStatus]] = None,
    ) -> List[ReviewQueueItem]:
        requested_statuses = set(statuses or [ReviewStatus.PENDING_HUMAN_REVIEW, ReviewStatus.CORRECTION_REQUESTED, ReviewStatus.CORRECTED])
        items: List[ReviewQueueItem] = []
        for run in self.store.workflow_runs.values():
            if environment and run.environment != environment:
                continue
            if app_namespace and run.app_namespace != app_namespace:
                continue
            if run.review_status not in requested_statuses:
                continue
            if not self._has_permission(actor_id, run.app_namespace, run.environment, Permission.REVIEW_OUTPUT):
                continue
            items.append(
                ReviewQueueItem(
                    workflow_run_id=run.workflow_run_id,
                    app_namespace=run.app_namespace,
                    environment=run.environment,
                    review_status=run.review_status,
                    risk_level=run.risk_level,
                    submitter=run.uploader_id,
                    trace_id=run.trace_id,
                    review_token=run.review_version,
                )
            )
        return items

    def get_review_token(self, workflow_run_id: str) -> int:
        return self.store.get_review_token(workflow_run_id)

    def approve_output(self, workflow_run_id: str, reviewer_id: str, *, expected_token: int, comment: str = "") -> None:
        run = self._authorize_output_action(workflow_run_id, reviewer_id)
        self._assert_current_token(workflow_run_id, expected_token)
        self.store.update_review_status(run.workflow_run_id, reviewer_id, ReviewStatus.APPROVED, comment)

    def reject_output(self, workflow_run_id: str, reviewer_id: str, *, expected_token: int, reason: str) -> None:
        if not reason:
            raise ValueError("rejection reason is required")
        run = self._authorize_output_action(workflow_run_id, reviewer_id)
        self._assert_current_token(workflow_run_id, expected_token)
        self.store.update_review_status(run.workflow_run_id, reviewer_id, ReviewStatus.REJECTED, reason)

    def request_correction(self, workflow_run_id: str, reviewer_id: str, *, expected_token: int, comment: str) -> None:
        run = self._authorize_output_action(workflow_run_id, reviewer_id)
        self._assert_current_token(workflow_run_id, expected_token)
        self.store.update_review_status(run.workflow_run_id, reviewer_id, ReviewStatus.CORRECTION_REQUESTED, comment)

    def submit_correction(self, workflow_run_id: str, reviewer_id: str, *, expected_token: int, comment: str) -> None:
        run = self._authorize_output_action(workflow_run_id, reviewer_id)
        self._assert_current_token(workflow_run_id, expected_token)
        self.store.update_review_status(run.workflow_run_id, reviewer_id, ReviewStatus.CORRECTED, comment)

    def comment_on_output(self, workflow_run_id: str, reviewer_id: str, *, expected_token: int, comment: str) -> None:
        run = self._authorize_output_action(workflow_run_id, reviewer_id)
        self._assert_current_token(workflow_run_id, expected_token)
        self.store.comment_on_review(run.workflow_run_id, reviewer_id, comment)

    def propose_write_action(
        self,
        *,
        workflow_run_id: str,
        proposer_actor_id: str,
        app_namespace: str,
        tool_namespace: str,
        target_system: str,
        payload_reference: str,
        expected_effect: str,
    ) -> WriteActionRecord:
        run = self.store.workflow_runs[workflow_run_id]
        if not self._has_permission(proposer_actor_id, app_namespace, run.environment, Permission.EXECUTE_TOOL):
            raise PermissionError("actor lacks Execute Tool permission")
        return self.store.create_write_action(
            workflow_run_id=workflow_run_id,
            app_namespace=app_namespace,
            tool_namespace=tool_namespace,
            target_system=target_system,
            payload_reference=payload_reference,
            expected_effect=expected_effect,
            proposer_actor_id=proposer_actor_id,
        )

    def require_write_action_confirmation(self, write_action_id: str, *, actor_id: str, expected_token: int) -> None:
        self._assert_write_action_token(write_action_id, expected_token)
        self.store.transition_write_action(
            write_action_id=write_action_id,
            actor_id=actor_id,
            next_state=WriteActionState.CONFIRMATION_REQUIRED,
        )

    def confirm_write_action(self, write_action_id: str, *, reviewer_id: str, expected_token: int, comment: str = "") -> None:
        record = self.store.write_action_records[write_action_id]
        if not self._has_permission(reviewer_id, record.app_namespace, record.environment, Permission.CONFIRM_WRITE_ACTION):
            raise PermissionError("reviewer lacks Confirm Write Action permission")
        self._assert_write_action_token(write_action_id, expected_token)
        self.store.transition_write_action(
            write_action_id=write_action_id,
            actor_id=reviewer_id,
            next_state=WriteActionState.CONFIRMED,
            comment=comment,
        )

    def reject_write_action(self, write_action_id: str, *, reviewer_id: str, expected_token: int, reason: str) -> None:
        if not reason:
            raise ValueError("rejection reason is required")
        record = self.store.write_action_records[write_action_id]
        if not self._has_permission(reviewer_id, record.app_namespace, record.environment, Permission.CONFIRM_WRITE_ACTION):
            raise PermissionError("reviewer lacks Confirm Write Action permission")
        self._assert_write_action_token(write_action_id, expected_token)
        self.store.transition_write_action(
            write_action_id=write_action_id,
            actor_id=reviewer_id,
            next_state=WriteActionState.REJECTED,
            comment=reason,
        )

    def execute_confirmed_write_action(self, write_action_id: str, *, actor_id: str, expected_token: int) -> None:
        record = self.store.write_action_records[write_action_id]
        if record.state != WriteActionState.CONFIRMED:
            raise ValueError("write action must be confirmed before execution")
        self._assert_write_action_token(write_action_id, expected_token)
        self.store.transition_write_action(
            write_action_id=write_action_id,
            actor_id=actor_id,
            next_state=WriteActionState.EXECUTED,
        )

    def get_write_action_token(self, write_action_id: str) -> int:
        return self.store.get_write_action_token(write_action_id)

    def _authorize_output_action(self, workflow_run_id: str, reviewer_id: str) -> WorkflowRun:
        run = self.store.workflow_runs[workflow_run_id]
        if not self._has_permission(reviewer_id, run.app_namespace, run.environment, Permission.REVIEW_OUTPUT):
            raise PermissionError("reviewer lacks Review Output permission")
        return run

    def _assert_current_token(self, workflow_run_id: str, expected_token: int) -> None:
        current_token = self.store.get_review_token(workflow_run_id)
        if expected_token != current_token:
            raise StaleReviewSubmissionError(
                f"stale review submission: expected review token {expected_token}, current is {current_token}"
            )

    def _assert_write_action_token(self, write_action_id: str, expected_token: int) -> None:
        current_token = self.store.get_write_action_token(write_action_id)
        if expected_token != current_token:
            raise StaleReviewSubmissionError(
                f"stale write-action submission: expected token {expected_token}, current is {current_token}"
            )

    def _has_permission(self, actor_id: str, app_namespace: str, environment: Environment, permission: Permission) -> bool:
        return any(
            assignment.allows(
                actor_id=actor_id,
                app_namespace=app_namespace,
                environment=environment,
                permission=permission,
            )
            for assignment in self.permission_assignments
        )
