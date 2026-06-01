from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from supabase import Client, create_client

from apps.api.manifest import MetadataLookup, PrototypeManifest
from platform_sdk.errors import PlatformError

KNOWN_DASHBOARD_ERROR_CODES = (
    "AUTH_DENIED",
    "AUTH_REQUIRED",
    "CONFIGURATION_ERROR",
    "CONNECTOR_ERROR",
    "EVALUATION_CASE_INVALID",
    "EVALUATION_RESULT_INVALID",
    "EVALUATION_RUNTIME_ERROR",
    "JUDGE_MODEL_UNAVAILABLE",
    "MLFLOW_EVALUATION_ERROR",
    "NOT_FOUND",
    "POLICY_DENIED",
    "RUNTIME_ERROR",
)


class SupabasePlatformStore(MetadataLookup):
    def __init__(self, client: Client) -> None:
        self.client = client

    @classmethod
    def from_env(cls) -> SupabasePlatformStore:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not key:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required",
                component="supabase_store",
                retryable=True,
            )
        return cls(create_client(url, key))

    def owner_exists(self, actor_id: str) -> bool:
        response = self.client.table("local_identities").select("actor_id").eq("actor_id", actor_id).limit(1).execute()
        return bool(response.data)

    def actor_by_id(self, actor_id: str) -> dict[str, Any] | None:
        response = (
            self.client.table("local_identities")
            .select("actor_id,display_name,role")
            .eq("actor_id", actor_id)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def model_alias_enabled(self, alias: str) -> bool:
        response = (
            self.client.table("model_aliases")
            .select("alias,enabled")
            .eq("alias", alias)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def connector_enabled(self, connector_name: str) -> bool:
        response = (
            self.client.table("connectors")
            .select("connector_name,enabled")
            .eq("connector_name", connector_name)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def actor_has_permission(self, prototype_name: str, actor_id: str, permission: str) -> bool:
        response = (
            self.client.table("prototype_permissions")
            .select("prototype_name")
            .eq("prototype_name", prototype_name)
            .eq("actor_id", actor_id)
            .eq("permission", permission)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def active_prototype(self, name: str) -> dict[str, Any] | None:
        response = self.client.table("prototypes").select("*").eq("name", name).limit(1).execute()
        return response.data[0] if response.data else None

    def active_prototype_by_namespace(self, namespace: str) -> dict[str, Any] | None:
        response = self.client.table("prototypes").select("*").eq("namespace", namespace).limit(1).execute()
        return response.data[0] if response.data else None

    def list_prototypes(self) -> list[dict[str, Any]]:
        response = (
            self.client.table("prototypes")
            .select(
                "name,namespace,display_name,owner_actor_id,model_alias,risk_level,"
                "enabled,environment,active_version_id"
            )
            .order("name")
            .execute()
        )
        return response.data or []

    def ensure_session(self, actor_id: str, environment: str, session_id: str | None = None) -> str:
        resolved_session_id = session_id or f"session_{uuid4().hex}"
        existing = (
            self.client.table("local_sessions")
            .select("session_id,actor_id")
            .eq("session_id", resolved_session_id)
            .limit(1)
            .execute()
        )
        if existing.data:
            if existing.data[0]["actor_id"] != actor_id:
                raise PlatformError(
                    error_code="POLICY_DENIED",
                    message="Session does not belong to actor",
                    component="supabase_store",
                    retryable=False,
                    details={"session_id": resolved_session_id, "actor_id": actor_id},
                )
            return resolved_session_id

        self.client.table("local_sessions").insert(
            {
                "session_id": resolved_session_id,
                "actor_id": actor_id,
                "environment": environment,
            }
        ).execute()
        return resolved_session_id

    def insert_run(self, run: dict[str, Any]) -> dict[str, Any]:
        response = self.client.table("prototype_runs").insert(run).execute()
        return response.data[0] if response.data else run

    def update_run_status(self, run_id: str, status: str, error_code: str | None = None) -> None:
        payload: dict[str, Any] = {"status": status, "error_code": error_code}
        if status in {"succeeded", "failed", "cancelled"}:
            payload["completed_at"] = datetime.now(UTC).isoformat()
        self.client.table("prototype_runs").update(payload).eq("prototype_run_id", run_id).execute()

    def run_by_id(self, run_id: str) -> dict[str, Any] | None:
        response = self.client.table("prototype_runs").select("*").eq("prototype_run_id", run_id).limit(1).execute()
        return response.data[0] if response.data else None

    def insert_message(self, message: dict[str, Any]) -> str:
        message_id = message.get("message_id") or f"message_{uuid4().hex}"
        row = {"message_id": message_id, **message}
        self.client.table("chat_messages").insert(row).execute()
        return message_id

    def insert_model_call(self, model_call: dict[str, Any]) -> str:
        model_call_id = model_call.get("model_call_id") or f"model_call_{uuid4().hex}"
        row = {"model_call_id": model_call_id, **model_call}
        self.client.table("model_calls").insert(row).execute()
        return model_call_id

    def declared_tool(
        self,
        prototype_version_id: str,
        connector_name: str,
        connector_action: str,
    ) -> dict[str, Any] | None:
        response = (
            self.client.table("prototype_tools")
            .select("prototype_name,tool_name,tool_kind,tool_mode,connector_name,connector_action")
            .eq("prototype_version_id", prototype_version_id)
            .eq("connector_name", connector_name)
            .eq("connector_action", connector_action)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def insert_tool_call(self, row: dict[str, Any]) -> str:
        tool_call_id = row.get("tool_call_id") or f"tool_call_{uuid4().hex}"
        payload = {"tool_call_id": tool_call_id, **row}
        self.client.table("tool_calls").insert(payload).execute()
        return tool_call_id

    def update_tool_call_status(
        self,
        tool_call_id: str,
        status: str,
        error_code: str | None,
        output_snapshot: dict[str, Any],
    ) -> None:
        payload: dict[str, Any] = {
            "status": status,
            "error_code": error_code,
            "output_snapshot": output_snapshot,
        }
        if status in {"succeeded", "failed", "denied"}:
            payload["completed_at"] = datetime.now(UTC).isoformat()
        self.client.table("tool_calls").update(payload).eq("tool_call_id", tool_call_id).execute()

    def insert_service_action(self, row: dict[str, Any]) -> str:
        service_action_id = row.get("service_action_id") or f"service_action_{uuid4().hex}"
        payload = {"service_action_id": service_action_id, **row}
        self.client.table("service_actions").insert(payload).execute()
        return service_action_id

    def service_action_by_id(self, service_action_id: str) -> dict[str, Any] | None:
        response = (
            self.client.table("service_actions")
            .select("*")
            .eq("service_action_id", service_action_id)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def update_service_action_status(self, service_action_id: str, status: str) -> None:
        payload: dict[str, Any] = {"status": status, "decided_at": datetime.now(UTC).isoformat()}
        self.client.table("service_actions").update(payload).eq("service_action_id", service_action_id).execute()

    def insert_service_action_decision(self, row: dict[str, Any]) -> str:
        decision_id = row.get("service_action_decision_id") or f"service_action_decision_{uuid4().hex}"
        payload = {"service_action_decision_id": decision_id, **row}
        self.client.table("service_action_decisions").insert(payload).execute()
        return decision_id

    def decide_service_action(
        self,
        service_action_id: str,
        new_status: str,
        audit_event: dict[str, Any],
        decision: dict[str, Any],
    ) -> tuple[str, str]:
        audit_event_id = audit_event.get("audit_event_id") or f"audit_{uuid4().hex}"
        decision_id = decision.get("service_action_decision_id") or f"service_action_decision_{uuid4().hex}"
        try:
            response = self.client.rpc(
                "decide_service_action_transaction",
                {
                    "p_service_action_id": service_action_id,
                    "p_new_status": new_status,
                    "p_audit_event_id": audit_event_id,
                    "p_audit_event": audit_event,
                    "p_decision_id": decision_id,
                    "p_reviewer_actor_id": decision["reviewer_actor_id"],
                    "p_decision": decision["decision"],
                    "p_reason_redacted": decision.get("reason_redacted"),
                    "p_decision_metadata_snapshot": decision.get("metadata_snapshot", {}),
                },
            ).execute()
        except Exception as exc:
            if "no longer pending review" in str(exc):
                raise PlatformError(
                    error_code="POLICY_DENIED",
                    message="Service action is no longer pending review",
                    component="supabase_store",
                    retryable=False,
                    details={"service_action_id": service_action_id},
                ) from exc
            raise PlatformError(
                error_code="RUNTIME_ERROR",
                message="Service action decision could not be recorded",
                component="supabase_store",
                retryable=True,
                prototype_namespace=str(audit_event.get("prototype_namespace") or ""),
                prototype_run_id=str(audit_event.get("prototype_run_id") or ""),
                trace_id=str(audit_event.get("trace_id") or ""),
                details={"service_action_id": service_action_id},
            ) from exc

        if response.data:
            row = response.data[0]
            return str(row["audit_event_id"]), str(row["service_action_decision_id"])
        return str(audit_event_id), str(decision_id)

    def insert_feedback_event(self, row: dict[str, Any]) -> str:
        feedback_event_id = row.get("feedback_event_id") or f"feedback_{uuid4().hex}"
        payload = {"feedback_event_id": feedback_event_id, **row}
        self.client.table("feedback_events").insert(payload).execute()
        return feedback_event_id

    def feedback_event_by_id(self, feedback_event_id: str) -> dict[str, Any] | None:
        response = (
            self.client.table("feedback_events")
            .select("*")
            .eq("feedback_event_id", feedback_event_id)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def mark_feedback_eval_candidate(self, feedback_event_id: str, metadata_snapshot: dict[str, Any]) -> None:
        self.client.table("feedback_events").update(
            {"is_eval_candidate": True, "metadata_snapshot": metadata_snapshot}
        ).eq("feedback_event_id", feedback_event_id).execute()

    def insert_evaluation_run(self, row: dict[str, Any]) -> str:
        evaluation_run_id = row.get("evaluation_run_id") or f"eval_run_{uuid4().hex}"
        payload = {"evaluation_run_id": evaluation_run_id, **row}
        self.client.table("evaluation_runs").insert(payload).execute()
        return evaluation_run_id

    def update_evaluation_run(self, evaluation_run_id: str, updates: dict[str, Any]) -> None:
        payload = dict(updates)
        if payload.get("status") in {"passed", "failed", "error"}:
            payload["completed_at"] = datetime.now(UTC).isoformat()
        self.client.table("evaluation_runs").update(payload).eq("evaluation_run_id", evaluation_run_id).execute()

    def insert_evaluation_item(self, row: dict[str, Any]) -> str:
        evaluation_item_id = row.get("evaluation_item_id") or f"eval_item_{uuid4().hex}"
        payload = {"evaluation_item_id": evaluation_item_id, **row}
        self.client.table("evaluation_items").insert(payload).execute()
        return evaluation_item_id

    def insert_evaluation_score(self, row: dict[str, Any]) -> str:
        evaluation_score_id = row.get("evaluation_score_id") or f"eval_score_{uuid4().hex}"
        payload = {"evaluation_score_id": evaluation_score_id, **row}
        self.client.table("evaluation_scores").insert(payload).execute()
        return evaluation_score_id

    def evaluation_run_by_id(self, evaluation_run_id: str) -> dict[str, Any] | None:
        response = (
            self.client.table("evaluation_runs")
            .select("*")
            .eq("evaluation_run_id", evaluation_run_id)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def evaluation_items_for_run(self, evaluation_run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("evaluation_items")
            .select("*")
            .eq("evaluation_run_id", evaluation_run_id)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def evaluation_scores_for_item(self, evaluation_item_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("evaluation_scores")
            .select("*")
            .eq("evaluation_item_id", evaluation_item_id)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def list_evaluation_runs(self, prototype_name: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        query = self.client.table("evaluation_runs").select("*").order("started_at", desc=True).limit(limit)
        if prototype_name:
            query = query.eq("prototype_name", prototype_name)
        response = query.execute()
        return response.data or []

    def dashboard_run_metrics(self, prototype_name: str | None = None) -> dict[str, Any]:
        latency_rows = self.recent_runs(prototype_name=prototype_name, limit=1000)
        latencies: list[int] = []
        for row in latency_rows:
            latency_ms = self._latency_ms_for_dashboard(row)
            if latency_ms is not None:
                latencies.append(latency_ms)
        return {
            "run_count": self._count_rows("prototype_runs", prototype_name=prototype_name),
            "sampled_run_count": len(latencies),
            "succeeded_count": self._count_rows(
                "prototype_runs",
                prototype_name=prototype_name,
                filters={"status": "succeeded"},
            ),
            "failed_count": self._count_rows(
                "prototype_runs",
                prototype_name=prototype_name,
                filters={"status": "failed"},
            ),
            "error_counts": self.dashboard_error_counts(prototype_name=prototype_name),
            "latency_ms": latencies,
        }

    def dashboard_error_counts(self, prototype_name: str | None = None) -> dict[str, int]:
        counts: dict[str, int] = {}
        for error_code in KNOWN_DASHBOARD_ERROR_CODES:
            count = self._count_rows(
                "prototype_runs",
                prototype_name=prototype_name,
                filters={"error_code": error_code},
            )
            if count:
                counts[error_code] = count
        return counts

    def dashboard_action_metrics(self, prototype_name: str | None = None) -> dict[str, Any]:
        action_statuses: dict[str, int] = {"proposed": 0, "confirmed_local_only": 0, "rejected": 0}
        for status in action_statuses:
            action_statuses[status] = self._count_rows(
                "service_actions",
                prototype_name=prototype_name,
                filters={"status": status},
            )
        decision_query = self.client.table("service_action_decisions").select(
            "service_action_decision_id,service_actions!inner(prototype_name)",
            count="exact",
        )
        if prototype_name:
            decision_query = decision_query.eq("service_actions.prototype_name", prototype_name)
        decision_response = decision_query.execute()
        return {
            "proposed_actions": action_statuses,
            "action_decisions": {"count": int(getattr(decision_response, "count", None) or 0)},
        }

    def dashboard_feedback_metrics(self, prototype_name: str | None = None) -> dict[str, int]:
        metrics = {"thumbs_up": 0, "thumbs_down": 0, "neutral": 0, "eval_candidates": 0}
        for rating in ("thumbs_up", "thumbs_down", "neutral"):
            metrics[rating] = self._count_rows(
                "feedback_events",
                prototype_name=prototype_name,
                filters={"rating": rating},
            )
        metrics["eval_candidates"] = self._count_rows(
            "feedback_events",
            prototype_name=prototype_name,
            filters={"is_eval_candidate": True},
        )
        return metrics

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        query = (
            self.client.table("prototype_runs")
            .select(
                "prototype_run_id,trace_id,prototype_name,prototype_namespace,prototype_version_id,"
                "actor_id,session_id,model_alias,status,error_code,started_at,completed_at,"
                "mlflow_run_id,mlflow_trace_id"
            )
            .order("started_at", desc=True)
            .limit(limit)
        )
        if prototype_name:
            query = query.eq("prototype_name", prototype_name)
        response = query.execute()
        return response.data or []

    def all_runs_for_dashboard(self, prototype_name: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        return self.recent_runs(prototype_name=prototype_name, limit=limit)

    def error_rows_for_dashboard(self, prototype_name: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        return [
            {"error_code": error_code, "count": count}
            for error_code, count in sorted(self.dashboard_error_counts(prototype_name=prototype_name).items())
        ]

    def _count_rows(
        self,
        table: str,
        *,
        prototype_name: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> int:
        query = self.client.table(table).select("*", count="exact")
        if prototype_name:
            query = query.eq("prototype_name", prototype_name)
        for column, value in (filters or {}).items():
            query = query.eq(column, value)
        response = query.execute()
        count = getattr(response, "count", None)
        if count is not None:
            return int(count)
        return len(response.data or [])

    def _latency_ms_for_dashboard(self, run: dict[str, Any]) -> int | None:
        started_at = run.get("started_at")
        completed_at = run.get("completed_at")
        if not started_at or not completed_at:
            return None
        try:
            start = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
            end = datetime.fromisoformat(str(completed_at).replace("Z", "+00:00"))
        except ValueError:
            return None
        return max(0, int((end - start).total_seconds() * 1000))

    def message_belongs_to_run(self, run_id: str, message_id: str) -> bool:
        response = (
            self.client.table("chat_messages")
            .select("message_id")
            .eq("prototype_run_id", run_id)
            .eq("message_id", message_id)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def search_support_kb(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = (
            self.client.table("support_kb_documents")
            .select("document_id,title,body,tags")
            .eq("enabled", True)
            .limit(limit)
            .execute()
        )
        rows = response.data or []
        words = {part.lower() for part in query.split() if part.strip()}
        ranked = [
            row
            for row in rows
            if not words or any(word in row["title"].lower() or word in row["body"].lower() for word in words)
        ]
        return ranked[:limit] or rows[:limit]

    def update_model_call_status(
        self,
        model_call_id: str,
        status: str,
        error_code: str | None = None,
    ) -> None:
        payload: dict[str, Any] = {"status": status, "error_code": error_code}
        if status in {"succeeded", "failed", "denied"}:
            payload["completed_at"] = datetime.now(UTC).isoformat()
        self.client.table("model_calls").update(payload).eq("model_call_id", model_call_id).execute()

    def messages_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("chat_messages")
            .select("message_id,role,content_redacted,metadata_snapshot,status,error_code,created_at")
            .eq("prototype_run_id", run_id)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def model_calls_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("model_calls")
            .select(
                "model_call_id,status,model_alias,route_id,litellm_virtual_key_ref,"
                "error_code,request_metadata,response_metadata,started_at,completed_at"
            )
            .eq("prototype_run_id", run_id)
            .order("started_at")
            .execute()
        )
        return response.data or []

    def tool_calls_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("tool_calls")
            .select(
                "tool_call_id,connector_name,connector_action,tool_name,tool_mode,status,error_code,"
                "input_snapshot,output_snapshot,started_at,completed_at"
            )
            .eq("prototype_run_id", run_id)
            .order("started_at")
            .execute()
        )
        return response.data or []

    def service_actions_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("service_actions")
            .select(
                "service_action_id,connector_name,connector_action,connector_mode,tool_call_id,status,action_summary,"
                "payload_snapshot,created_at,decided_at"
            )
            .eq("prototype_run_id", run_id)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def service_action_decisions_for_run(self, run_id: str) -> list[dict[str, Any]]:
        actions = self.service_actions_for_run(run_id)
        action_ids = [action["service_action_id"] for action in actions]
        if not action_ids:
            return []
        response = (
            self.client.table("service_action_decisions")
            .select(
                "service_action_decision_id,service_action_id,reviewer_actor_id,decision,"
                "reason_redacted,metadata_snapshot,audit_event_id,created_at"
            )
            .in_("service_action_id", action_ids)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def feedback_events_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("feedback_events")
            .select(
                "feedback_event_id,message_id,rating,comment_redacted,is_eval_candidate,metadata_snapshot,created_at"
            )
            .eq("prototype_run_id", run_id)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def eval_candidate_feedback(self, prototype_name: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("feedback_events")
            .select(
                "feedback_event_id,prototype_run_id,prototype_name,prototype_namespace,prototype_version_id,"
                "actor_id,message_id,rating,comment_redacted,metadata_snapshot,created_at"
            )
            .eq("prototype_name", prototype_name)
            .eq("is_eval_candidate", True)
            .order("created_at")
            .execute()
        )
        candidates: list[dict[str, Any]] = []
        for row in response.data or []:
            input_redacted = self._candidate_input_for_feedback(
                self.messages_for_run(str(row["prototype_run_id"])),
                row.get("message_id"),
            )
            if input_redacted:
                candidates.append({**row, "input_redacted": input_redacted})
        return candidates

    @staticmethod
    def _candidate_input_for_feedback(messages: list[dict[str, Any]], message_id: object) -> str | None:
        if isinstance(message_id, str):
            for index, message in enumerate(messages):
                if message.get("message_id") != message_id:
                    continue
                if message.get("role") == "user":
                    return str(message.get("content_redacted", "")).strip() or None
                for previous in reversed(messages[:index]):
                    if previous.get("role") == "user":
                        return str(previous.get("content_redacted", "")).strip() or None
                return None

        for message in reversed(messages):
            if message.get("role") == "user":
                return str(message.get("content_redacted", "")).strip() or None
        return None

    def audit_events_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("audit_events")
            .select("audit_event_id,event_type,status,error_code,metadata_snapshot,created_at")
            .eq("prototype_run_id", run_id)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def version_by_id(self, version_id: str) -> dict[str, Any] | None:
        response = (
            self.client.table("prototype_versions")
            .select("*")
            .eq("prototype_version_id", version_id)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def version_by_fingerprint(self, prototype_name: str, fingerprint: str) -> dict[str, Any] | None:
        response = (
            self.client.table("prototype_versions")
            .select("*")
            .eq("prototype_name", prototype_name)
            .eq("fingerprint", fingerprint)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def upsert_registration(
        self,
        manifest: PrototypeManifest,
        fingerprint: str,
        source_snapshot: dict[str, object],
        idempotent_version: dict[str, Any] | None,
    ) -> dict[str, Any]:
        version_id = idempotent_version["prototype_version_id"] if idempotent_version else f"version_{uuid4().hex}"
        route_id = f"route_{uuid4().hex}"
        key_ref = f"env:PLATFORM_LITELLM_VIRTUAL_KEY_{manifest.name.upper()}"
        prototype_payload = {
            "name": manifest.name,
            "namespace": manifest.namespace,
            "display_name": manifest.display_name,
            "owner_actor_id": manifest.owner,
            "model_alias": manifest.model_alias,
            "risk_level": manifest.risk_level,
            "enabled": True,
            "environment": manifest.environment,
            "data_classification": manifest.data_classification,
            "auth_required": manifest.auth_required,
        }
        if not idempotent_version:
            self.client.table("prototypes").upsert(prototype_payload, on_conflict="name").execute()

            self.client.table("prototype_versions").insert(
                {
                    "prototype_version_id": version_id,
                    "prototype_name": manifest.name,
                    "namespace": manifest.namespace,
                    "fingerprint": fingerprint,
                    "manifest_snapshot": manifest.model_dump(mode="json"),
                    "source_snapshot": source_snapshot,
                    "status": "active",
                }
            ).execute()

        else:
            self.client.table("prototypes").upsert(prototype_payload, on_conflict="name").execute()

        self._ensure_route(
            route_id=route_id,
            prototype_name=manifest.name,
            prototype_version_id=version_id,
            model_alias=manifest.model_alias,
            litellm_virtual_key_ref=key_ref,
        )
        self._ensure_tools(manifest=manifest, prototype_version_id=version_id)
        self.client.table("prototypes").update({"active_version_id": version_id}).eq("name", manifest.name).execute()

        route = self.route_for_version(version_id)
        return {
            "prototype_version_id": version_id,
            "route_id": route["route_id"],
            "litellm_virtual_key_ref": route["litellm_virtual_key_ref"],
        }

    def _enabled_route_for_version(self, version_id: str, model_alias: str) -> dict[str, Any] | None:
        response = (
            self.client.table("prototype_model_routes")
            .select("*")
            .eq("prototype_version_id", version_id)
            .eq("model_alias", model_alias)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def _ensure_route(
        self,
        route_id: str,
        prototype_name: str,
        prototype_version_id: str,
        model_alias: str,
        litellm_virtual_key_ref: str,
    ) -> None:
        if self._enabled_route_for_version(prototype_version_id, model_alias):
            return
        self.client.table("prototype_model_routes").insert(
            {
                "route_id": route_id,
                "prototype_name": prototype_name,
                "prototype_version_id": prototype_version_id,
                "model_alias": model_alias,
                "litellm_virtual_key_ref": litellm_virtual_key_ref,
                "enabled": True,
            }
        ).execute()

    def _ensure_tools(self, manifest: PrototypeManifest, prototype_version_id: str) -> None:
        response = (
            self.client.table("prototype_tools")
            .select("tool_name")
            .eq("prototype_version_id", prototype_version_id)
            .execute()
        )
        existing_tools = {row["tool_name"] for row in response.data or []}
        for tool in manifest.tools:
            if tool.name in existing_tools:
                continue
            self.client.table("prototype_tools").insert(
                {
                    "prototype_tool_id": f"tool_{uuid4().hex}",
                    "prototype_name": manifest.name,
                    "prototype_version_id": prototype_version_id,
                    "tool_name": tool.name,
                    "tool_kind": tool.kind,
                    "tool_mode": tool.mode,
                    "connector_name": tool.connector_name,
                    "connector_action": tool.connector_action,
                }
            ).execute()

    def route_for_version(self, version_id: str) -> dict[str, Any]:
        response = (
            self.client.table("prototype_model_routes")
            .select("*")
            .eq("prototype_version_id", version_id)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        if not response.data:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="No enabled model route exists for prototype version",
                component="supabase_store",
                retryable=False,
                details={"prototype_version_id": version_id},
            )
        return response.data[0]

    def insert_audit_event(self, event: dict[str, Any]) -> str:
        audit_event_id = event.get("audit_event_id") or f"audit_{uuid4().hex}"
        row = {"audit_event_id": audit_event_id, **event}
        self.client.table("audit_events").insert(row).execute()
        return audit_event_id
