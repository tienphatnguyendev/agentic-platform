from __future__ import annotations

from typing import Any

from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class FeedbackService:
    def __init__(self, store: SupabasePlatformStore) -> None:
        self.store = store

    def record_feedback(
        self,
        run_id: str,
        actor_id: str,
        message_id: str | None,
        rating: str,
        comment: str | None,
        is_eval_candidate: bool,
    ) -> dict[str, object]:
        run = self._run(run_id)
        if actor_id != run["actor_id"]:
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Only the run actor can create feedback events",
                component="feedback",
                retryable=False,
                prototype_namespace=run.get("prototype_namespace"),
                prototype_run_id=run.get("prototype_run_id"),
                trace_id=run.get("trace_id"),
                details={
                    "prototype_run_id": run.get("prototype_run_id"),
                    "actor_id": actor_id,
                    "run_actor_id": run.get("actor_id"),
                },
            )
        if message_id and not self.store.message_belongs_to_run(run_id, message_id):
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Feedback message does not belong to run",
                component="feedback",
                retryable=False,
                prototype_namespace=run.get("prototype_namespace"),
                prototype_run_id=run.get("prototype_run_id"),
                trace_id=run.get("trace_id"),
                details={"prototype_run_id": run_id, "message_id": message_id},
            )

        feedback_event_id = self.store.insert_feedback_event(
            {
                "prototype_run_id": run["prototype_run_id"],
                "prototype_name": run["prototype_name"],
                "prototype_namespace": run["prototype_namespace"],
                "prototype_version_id": run["prototype_version_id"],
                "actor_id": actor_id,
                "trace_id": run["trace_id"],
                "environment": run["environment"],
                "message_id": message_id,
                "rating": rating,
                "comment_redacted": redact_sensitive_text(comment or ""),
                "is_eval_candidate": is_eval_candidate,
                "metadata_snapshot": _snapshot({"source": "api"}),
            }
        )
        audit_event_id = self._audit(
            run,
            actor_id,
            "feedback.recorded",
            {
                "feedback_event_id": feedback_event_id,
                "message_id": message_id,
                "rating": rating,
                "is_eval_candidate": is_eval_candidate,
            },
        )
        return {
            "feedback_event_id": feedback_event_id,
            "prototype_run_id": run_id,
            "message_id": message_id,
            "rating": rating,
            "is_eval_candidate": is_eval_candidate,
            "audit_event_id": audit_event_id,
        }

    def mark_eval_candidate(
        self,
        run_id: str,
        actor_id: str,
        message_id: str | None,
        feedback_event_id: str | None,
        reason: str | None,
    ) -> dict[str, object]:
        if feedback_event_id:
            feedback = self.store.feedback_event_by_id(feedback_event_id)
            if feedback is None or feedback.get("prototype_run_id") != run_id:
                raise PlatformError(
                    error_code="NOT_FOUND",
                    message="Feedback event was not found for run",
                    component="feedback",
                    retryable=False,
                    details={"prototype_run_id": run_id, "feedback_event_id": feedback_event_id},
                )
            run = self._run(run_id)
            self._ensure_feedback_actor(run, actor_id)
            existing_metadata = feedback.get("metadata_snapshot")
            metadata_snapshot = _snapshot(
                {
                    **(existing_metadata if isinstance(existing_metadata, dict) else {}),
                    "eval_candidate_reason": redact_sensitive_text(reason or ""),
                }
            )
            self.store.mark_feedback_eval_candidate(feedback_event_id, metadata_snapshot)
            audit_event_id = self._audit(
                run,
                actor_id,
                "feedback.eval_candidate_marked",
                {
                    "feedback_event_id": feedback_event_id,
                    "message_id": feedback.get("message_id"),
                    "eval_candidate_reason": redact_sensitive_text(reason or ""),
                },
            )
            return {
                "feedback_event_id": feedback_event_id,
                "is_eval_candidate": True,
                "audit_event_id": audit_event_id,
            }

        result = self.record_feedback(
            run_id,
            actor_id,
            message_id,
            rating="neutral",
            comment=reason,
            is_eval_candidate=True,
        )
        return {
            "feedback_event_id": result["feedback_event_id"],
            "is_eval_candidate": True,
            "audit_event_id": result["audit_event_id"],
        }

    def _run(self, run_id: str) -> dict[str, Any]:
        run = self.store.run_by_id(run_id)
        if run is None:
            raise PlatformError(
                error_code="NOT_FOUND",
                message="Prototype run was not found",
                component="feedback",
                retryable=False,
                details={"prototype_run_id": run_id},
            )
        return run

    def _ensure_feedback_actor(self, run: dict[str, Any], actor_id: str) -> None:
        if actor_id == run["actor_id"]:
            return
        if self.store.actor_has_permission(str(run["prototype_name"]), actor_id, "review_action"):
            return
        raise PlatformError(
            error_code="AUTH_DENIED",
            message="Actor is not allowed to record feedback for this run",
            component="feedback",
            retryable=False,
            prototype_namespace=run.get("prototype_namespace"),
            prototype_run_id=run.get("prototype_run_id"),
            trace_id=run.get("trace_id"),
            details={
                "prototype_run_id": run.get("prototype_run_id"),
                "prototype_name": run.get("prototype_name"),
                "actor_id": actor_id,
                "permission": "review_action",
            },
        )

    def _audit(
        self,
        run: dict[str, Any],
        actor_id: str,
        event_type: str,
        metadata: dict[str, Any],
    ) -> str:
        return self.store.insert_audit_event(
            {
                "event_type": event_type,
                "prototype_name": run["prototype_name"],
                "prototype_namespace": run["prototype_namespace"],
                "prototype_version_id": run["prototype_version_id"],
                "prototype_run_id": run["prototype_run_id"],
                "actor_id": actor_id,
                "trace_id": run["trace_id"],
                "environment": run["environment"],
                "status": "succeeded",
                "metadata_snapshot": _snapshot(metadata),
            }
        )


def _snapshot(metadata: dict[str, Any]) -> dict[str, Any]:
    return {"schema_version": "1", "redaction_status": "redacted", **metadata}
