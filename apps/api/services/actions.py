from __future__ import annotations

from typing import Any

from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class ActionDecisionService:
    def __init__(self, store: SupabasePlatformStore) -> None:
        self.store = store

    def decide(
        self,
        action_id: str,
        reviewer_actor_id: str,
        decision: str,
        reason: str | None,
    ) -> dict[str, object]:
        action = self.store.service_action_by_id(action_id)
        if action is None:
            raise PlatformError(
                error_code="NOT_FOUND",
                message="Service action was not found",
                component="actions",
                retryable=False,
                details={"service_action_id": action_id},
            )

        if not self.store.owner_exists(reviewer_actor_id):
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Reviewer actor is unknown",
                component="actions",
                retryable=False,
                prototype_namespace=action.get("prototype_namespace"),
                prototype_run_id=action.get("prototype_run_id"),
                trace_id=action.get("trace_id"),
                details={"service_action_id": action_id, "actor_id": reviewer_actor_id},
            )

        if not self.store.actor_has_permission(action["prototype_name"], reviewer_actor_id, "review_action"):
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor is not allowed to review service actions",
                component="actions",
                retryable=False,
                prototype_namespace=action.get("prototype_namespace"),
                prototype_run_id=action.get("prototype_run_id"),
                trace_id=action.get("trace_id"),
                details={
                    "service_action_id": action_id,
                    "prototype_name": action.get("prototype_name"),
                    "actor_id": reviewer_actor_id,
                    "permission": "review_action",
                },
            )

        if action["status"] != "proposed":
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Service action is not pending review",
                component="actions",
                retryable=False,
                prototype_namespace=action.get("prototype_namespace"),
                prototype_run_id=action.get("prototype_run_id"),
                trace_id=action.get("trace_id"),
                details={"service_action_id": action_id, "status": action.get("status")},
            )

        new_status = "confirmed_local_only" if decision == "confirm_local_only" else "rejected"
        try:
            audit_event_id, decision_id = self.store.decide_service_action(
                action_id,
                new_status,
                {
                    "event_type": "service_action.decided",
                    "prototype_name": action.get("prototype_name"),
                    "prototype_namespace": action.get("prototype_namespace"),
                    "prototype_version_id": action.get("prototype_version_id"),
                    "prototype_run_id": action.get("prototype_run_id"),
                    "actor_id": reviewer_actor_id,
                    "trace_id": action.get("trace_id"),
                    "environment": action.get("environment"),
                    "status": "succeeded",
                    "metadata_snapshot": _snapshot(
                        {
                            "service_action_id": action_id,
                            "decision": decision,
                        }
                    ),
                },
                {
                    "service_action_id": action_id,
                    "reviewer_actor_id": reviewer_actor_id,
                    "decision": decision,
                    "reason_redacted": redact_sensitive_text(reason or ""),
                    "metadata_snapshot": _snapshot({}),
                },
            )
        except PlatformError as exc:
            if exc.prototype_run_id is None:
                exc.prototype_namespace = action.get("prototype_namespace")
                exc.prototype_run_id = action.get("prototype_run_id")
                exc.trace_id = action.get("trace_id")
            raise
        return {
            "service_action_id": action_id,
            "service_action_decision_id": decision_id,
            "status": new_status,
            "decision": decision,
            "audit_event_id": audit_event_id,
        }


def _snapshot(metadata: dict[str, Any]) -> dict[str, Any]:
    return {"schema_version": "1", "redaction_status": "redacted", **metadata}
