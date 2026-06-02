from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from platform_sdk import PlatformDeps
from platform_sdk.errors import PlatformError, redact_sensitive_text
from platform_sdk.runtime import PlatformActor


MAX_KB_RESULTS = 5
_SENSITIVE_KEYS = ("secret", "key", "token", "password", "credential", "authorization", "cookie")


def _redact_snapshot_value(value: Any, *, key: str | None = None) -> Any:
    if key and any(marker in key.lower() for marker in _SENSITIVE_KEYS):
        return "[REDACTED]"
    if isinstance(value, Mapping):
        return {
            item_key: _redact_snapshot_value(item_value, key=str(item_key))
            for item_key, item_value in value.items()
        }
    if isinstance(value, list):
        return [_redact_snapshot_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact_snapshot_value(item) for item in value)
    if isinstance(value, str):
        return redact_sensitive_text(value)
    return value


def _snapshot(payload: Mapping[str, Any]) -> dict[str, Any]:
    redacted = {key: _redact_snapshot_value(value, key=str(key)) for key, value in payload.items()}
    return {"schema_version": "1", "redaction_status": "redacted", **redacted}


class PlatformRuntimeAdapter:
    def __init__(self, store: Any) -> None:
        self.store = store

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        prototype = self._prototype(deps)
        actor = self.store.actor_by_id(deps.actor_id)
        if actor is None:
            audit_event_id = self._audit(deps, "auth.denied", "denied", "AUTH_DENIED", {"permission": permission})
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor is unknown",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                audit_event_id=audit_event_id,
            )
        if not self.store.actor_has_permission(prototype["name"], deps.actor_id, permission):
            audit_event_id = self._audit(deps, "auth.denied", "denied", "AUTH_DENIED", {"permission": permission})
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor lacks local permission",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                audit_event_id=audit_event_id,
                details={"permission": permission},
            )

    def current_user(self, deps: PlatformDeps) -> PlatformActor:
        actor = self.store.actor_by_id(deps.actor_id)
        if actor is None:
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor is unknown",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
            )
        return PlatformActor(
            actor_id=actor["actor_id"],
            display_name=actor["display_name"],
            role=actor["role"],
        )

    def database(self, name: str, deps: PlatformDeps) -> Any:
        if name == "support-kb":
            return SupportKnowledgeBaseConnector(self, deps)
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="Unknown managed database connector",
            component="platform_runtime",
            retryable=False,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            details={"connector_name": name},
        )

    def service(self, name: str, deps: PlatformDeps) -> Any:
        if name == "jira":
            return FakeJiraService(self, deps)
        if name == "slack":
            return FakeSlackService(self, deps)
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="Unknown managed service connector",
            component="platform_runtime",
            retryable=False,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            details={"connector_name": name},
        )

    def record_feedback(
        self,
        feedback: Mapping[str, Any],
        deps: PlatformDeps | None = None,
    ) -> dict[str, object]:
        if deps is None:
            raise PlatformError(
                error_code="AUTH_REQUIRED",
                message="Feedback requires run context",
                component="platform_runtime",
                retryable=False,
            )
        rating = str(feedback.get("rating", "neutral"))
        if rating not in {"thumbs_up", "thumbs_down", "neutral"}:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="Feedback rating is not allowed",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                details={"rating": rating},
            )
        message_id = feedback.get("message_id")
        if message_id is not None and not isinstance(message_id, str):
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="Feedback message_id must be a string",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                details={"message_id_type": type(message_id).__name__},
            )
        if isinstance(message_id, str) and not self.store.message_belongs_to_run(deps.prototype_run_id, message_id):
            audit_event_id = self._audit(
                deps,
                "feedback.policy_denied",
                "denied",
                "POLICY_DENIED",
                {"message_id": message_id},
            )
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Feedback message does not belong to run",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                audit_event_id=audit_event_id,
            )
        row = self._base_row(deps) | {
            "message_id": message_id,
            "rating": rating,
            "comment_redacted": redact_sensitive_text(str(feedback.get("comment", ""))) or None,
            "is_eval_candidate": bool(feedback.get("is_eval_candidate", False)),
            "metadata_snapshot": _snapshot({"source": "sdk"}),
        }
        feedback_event_id = self.store.insert_feedback_event(row)
        audit_event_id = self._audit(
            deps,
            "feedback.recorded",
            "succeeded",
            None,
            {"feedback_event_id": feedback_event_id},
        )
        return {
            "feedback_event_id": feedback_event_id,
            "prototype_run_id": deps.prototype_run_id,
            "rating": rating,
            "is_eval_candidate": row["is_eval_candidate"],
            "audit_event_id": audit_event_id,
        }

    def check_declared_tool(
        self,
        deps: PlatformDeps,
        connector_name: str,
        connector_action: str,
        expected_kind: str,
        expected_mode: str,
    ) -> dict[str, Any]:
        tool = self.store.declared_tool(deps.prototype_version_id, connector_name, connector_action)
        if tool is None:
            audit_event_id = self._audit(
                deps,
                "connector.policy_denied",
                "denied",
                "POLICY_DENIED",
                {"connector_name": connector_name, "connector_action": connector_action},
            )
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Connector action is not declared for this prototype version",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                audit_event_id=audit_event_id,
                details={"connector_name": connector_name, "connector_action": connector_action},
            )
        if tool["tool_kind"] != expected_kind or tool["tool_mode"] != expected_mode:
            audit_event_id = self._audit(
                deps,
                "connector.policy_denied",
                "denied",
                "POLICY_DENIED",
                {
                    "connector_name": connector_name,
                    "connector_action": connector_action,
                    "tool_kind": tool["tool_kind"],
                    "tool_mode": tool["tool_mode"],
                    "expected_kind": expected_kind,
                    "expected_mode": expected_mode,
                },
            )
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Connector declaration mode does not match requested operation",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                audit_event_id=audit_event_id,
                details={
                    "connector_name": connector_name,
                    "connector_action": connector_action,
                    "expected_kind": expected_kind,
                    "expected_mode": expected_mode,
                },
            )
        return tool

    def insert_tool_call(
        self,
        deps: PlatformDeps,
        tool: Mapping[str, Any],
        input_snapshot: dict[str, Any],
    ) -> str:
        row = self._base_row(deps) | {
            "connector_name": tool["connector_name"],
            "connector_action": tool["connector_action"],
            "tool_name": tool["tool_name"],
            "tool_mode": tool["tool_mode"],
            "status": "attempted",
            "input_snapshot": input_snapshot,
            "output_snapshot": {"schema_version": "1", "redaction_status": "redacted"},
        }
        return self.store.insert_tool_call(row)

    def update_tool_call(
        self,
        tool_call_id: str,
        status: str,
        error_code: str | None,
        output_snapshot: dict[str, Any],
    ) -> None:
        self.store.update_tool_call_status(tool_call_id, status, error_code, output_snapshot)

    def fail_tool_call(
        self,
        deps: PlatformDeps,
        tool_call_id: str,
        connector_name: str,
        exc: Exception,
    ) -> PlatformError:
        try:
            self.update_tool_call(
                tool_call_id,
                "failed",
                "CONNECTOR_ERROR",
                _snapshot({"error": str(exc), "connector_name": connector_name}),
            )
        except Exception:
            pass
        audit_event_id = self._audit(
            deps,
            "connector.failed",
            "failed",
            "CONNECTOR_ERROR",
            {"tool_call_id": tool_call_id, "connector_name": connector_name, "error": str(exc)},
        )
        return PlatformError(
            error_code="CONNECTOR_ERROR",
            message=f"{connector_name} connector failed",
            component="platform_runtime",
            retryable=True,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            audit_event_id=audit_event_id,
        )

    def _prototype(self, deps: PlatformDeps) -> dict[str, Any]:
        prototype = self.store.active_prototype_by_namespace(deps.prototype_namespace)
        if not prototype:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="Prototype namespace is unknown",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
                details={"prototype_namespace": deps.prototype_namespace},
            )
        return prototype

    def _base_row(self, deps: PlatformDeps) -> dict[str, Any]:
        prototype = self._prototype(deps)
        return {
            "prototype_run_id": deps.prototype_run_id,
            "prototype_name": prototype["name"],
            "prototype_namespace": deps.prototype_namespace,
            "prototype_version_id": deps.prototype_version_id,
            "actor_id": deps.actor_id,
            "trace_id": deps.trace_id,
            "environment": deps.environment,
        }

    def _audit(
        self,
        deps: PlatformDeps,
        event_type: str,
        status: str,
        error_code: str | None,
        metadata: Mapping[str, Any],
    ) -> str:
        base = self._base_row(deps)
        return self.store.insert_audit_event(
            {
                "event_type": event_type,
                "prototype_name": base["prototype_name"],
                "prototype_namespace": base["prototype_namespace"],
                "prototype_version_id": base["prototype_version_id"],
                "prototype_run_id": base["prototype_run_id"],
                "actor_id": base["actor_id"],
                "trace_id": base["trace_id"],
                "environment": base["environment"],
                "status": status,
                "error_code": error_code,
                "metadata_snapshot": _snapshot(dict(metadata)),
            }
        )


class SupportKnowledgeBaseConnector:
    def __init__(self, runtime: PlatformRuntimeAdapter, deps: PlatformDeps) -> None:
        self.runtime = runtime
        self.deps = deps

    async def __aenter__(self) -> SupportKnowledgeBaseConnector:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def vector_search(self, query: str, limit: int = MAX_KB_RESULTS) -> list[dict[str, object]]:
        selected_limit = min(max(limit, 1), MAX_KB_RESULTS)
        tool = self.runtime.check_declared_tool(self.deps, "support-kb", "search", "database", "read")
        tool_call_id = self.runtime.insert_tool_call(
            self.deps,
            tool,
            _snapshot({"query": query, "limit": selected_limit}),
        )
        try:
            results = self.runtime.store.search_support_kb(query, selected_limit)
            output = {"results": results, "count": len(results)}
            self.runtime.update_tool_call(tool_call_id, "succeeded", None, _snapshot(output))
            self.runtime._audit(
                self.deps,
                "connector.tool_call.succeeded",
                "succeeded",
                None,
                {
                    "tool_call_id": tool_call_id,
                    "connector_name": "support-kb",
                    "connector_action": "search",
                    "result_count": len(results),
                },
            )
            return results
        except Exception as exc:
            raise self.runtime.fail_tool_call(self.deps, tool_call_id, "support-kb", exc) from exc


class FakeJiraService:
    def __init__(self, runtime: PlatformRuntimeAdapter, deps: PlatformDeps) -> None:
        self.runtime = runtime
        self.deps = deps

    async def __aenter__(self) -> FakeJiraService:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def create_issue(self, issue: str, priority: str) -> dict[str, object]:
        self.runtime.require_permission(self.deps, "chat")
        tool = self.runtime.check_declared_tool(self.deps, "jira", "create_ticket", "service", "proposed_write")
        payload = _snapshot({"issue": issue, "priority": priority})
        tool_call_id = self.runtime.insert_tool_call(self.deps, tool, payload)
        summary = redact_sensitive_text(f"Create {priority} Jira ticket: {issue}")
        try:
            service_action_id = self.runtime.store.insert_service_action(
                self.runtime._base_row(self.deps)
                | {
                    "connector_name": "jira",
                    "connector_action": "create_ticket",
                    "connector_mode": "proposed_write",
                    "tool_call_id": tool_call_id,
                    "status": "proposed",
                    "action_summary": summary,
                    "payload_snapshot": payload,
                }
            )
            self.runtime.update_tool_call(
                tool_call_id,
                "succeeded",
                None,
                _snapshot({"service_action_id": service_action_id, "status": "proposed"}),
            )
            self.runtime._audit(
                self.deps,
                "service_action.proposed",
                "succeeded",
                None,
                {"service_action_id": service_action_id, "connector_name": "jira"},
            )
        except PlatformError:
            raise
        except Exception as exc:
            raise self.runtime.fail_tool_call(self.deps, tool_call_id, "jira", exc) from exc
        return {
            "service_action_id": service_action_id,
            "status": "proposed",
            "connector_name": "jira",
            "connector_action": "create_ticket",
            "summary": summary,
        }


class FakeSlackService:
    def __init__(self, runtime: PlatformRuntimeAdapter, deps: PlatformDeps) -> None:
        self.runtime = runtime
        self.deps = deps

    async def __aenter__(self) -> FakeSlackService:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def notify(self, channel: str, message: str) -> dict[str, object]:
        tool = self.runtime.check_declared_tool(self.deps, "slack", "notify", "service", "local_custom_event")
        tool_call_id = self.runtime.insert_tool_call(
            self.deps,
            tool,
            _snapshot({"channel": channel, "message": message}),
        )
        try:
            self.runtime.update_tool_call(
                tool_call_id,
                "succeeded",
                None,
                _snapshot({"status": "recorded_local_event"}),
            )
            audit_event_id = self.runtime._audit(
                self.deps,
                "connector.slack.local_event",
                "succeeded",
                None,
                {"tool_call_id": tool_call_id, "channel": channel},
            )
        except PlatformError:
            raise
        except Exception as exc:
            raise self.runtime.fail_tool_call(self.deps, tool_call_id, "slack", exc) from exc
        return {
            "tool_call_id": tool_call_id,
            "status": "recorded_local_event",
            "audit_event_id": audit_event_id,
        }
