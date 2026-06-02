from __future__ import annotations

from collections.abc import Mapping
from inspect import isawaitable
from pathlib import Path
from typing import Any
from uuid import uuid4

from apps.api.prototype_loader import load_runtime_entrypoint
from apps.api.services.platform_runtime import PlatformRuntimeAdapter
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk import PlatformDeps, platform_context, platform_runtime
from platform_sdk.errors import PlatformError, redact_sensitive_text


class RunService:
    def __init__(self, store: SupabasePlatformStore, prototypes_root: Path) -> None:
        self.store = store
        self.prototypes_root = prototypes_root

    def create_run(
        self,
        prototype_name: str,
        actor_id: str,
        session_id: str | None,
        prototype_version_id: str | None,
    ) -> dict[str, object]:
        prototype = self._active_prototype(prototype_name)
        self._ensure_actor_exists(actor_id)
        self._ensure_chat_permission(prototype_name, actor_id)
        version = self._active_version(prototype, prototype_version_id)
        route = self.store.route_for_version(version["prototype_version_id"])
        session_id = self.store.ensure_session(
            actor_id=actor_id,
            environment=prototype.get("environment", "dev"),
            session_id=session_id,
        )
        run = self.store.insert_run(
            {
                "prototype_run_id": f"run_{uuid4().hex}",
                "trace_id": f"trace_{uuid4().hex}",
                "prototype_name": prototype["name"],
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version["prototype_version_id"],
                "actor_id": actor_id,
                "session_id": session_id,
                "environment": prototype.get("environment", "dev"),
                "model_alias": route["model_alias"],
                "route_id": route["route_id"],
                "status": "created",
            }
        )
        self.store.insert_audit_event(
            {
                "event_type": "prototype_run.created",
                "prototype_name": run["prototype_name"],
                "prototype_namespace": run["prototype_namespace"],
                "prototype_version_id": run["prototype_version_id"],
                "prototype_run_id": run["prototype_run_id"],
                "actor_id": run["actor_id"],
                "trace_id": run["trace_id"],
                "environment": run["environment"],
                "status": "succeeded",
                "metadata_snapshot": {"schema_version": "1", "route_id": run["route_id"]},
            }
        )
        return {
            "prototype_run_id": run["prototype_run_id"],
            "trace_id": run["trace_id"],
            "prototype_name": run["prototype_name"],
            "prototype_namespace": run["prototype_namespace"],
            "prototype_version_id": run["prototype_version_id"],
            "actor_id": run["actor_id"],
            "session_id": run["session_id"],
            "model_alias": run["model_alias"],
            "status": run["status"],
        }

    async def execute_message(self, run_id: str, message: str) -> dict[str, object]:
        run = self._run(run_id)
        route = self.store.route_for_version(run["prototype_version_id"])
        redacted_message = redact_sensitive_text(message)
        self.store.update_run_status(run_id, "running")
        user_message_id = self.store.insert_message(
            {
                "role": "user",
                "prototype_run_id": run_id,
                "content_redacted": redacted_message,
                "metadata_snapshot": {},
                "status": "succeeded",
            }
        )
        model_call_id = self.store.insert_model_call(
            {
                "prototype_run_id": run_id,
                "prototype_version_id": run["prototype_version_id"],
                "actor_id": run["actor_id"],
                "trace_id": run["trace_id"],
                "model_alias": run["model_alias"],
                "route_id": run["route_id"],
                "litellm_virtual_key_ref": route["litellm_virtual_key_ref"],
                "status": "attempted",
                "request_metadata": {"schema_version": "1", "message_id": user_message_id},
                "response_metadata": {},
            }
        )
        deps = PlatformDeps(
            prototype_run_id=run["prototype_run_id"],
            trace_id=run["trace_id"],
            prototype_namespace=run["prototype_namespace"],
            prototype_version_id=run["prototype_version_id"],
            environment=run["environment"],
            actor_id=run["actor_id"],
            session_id=run["session_id"],
            model_alias=run["model_alias"],
            permission_snapshot_id=f"permission:{run['prototype_name']}:{run['actor_id']}:chat",
            litellm_virtual_key_ref=route["litellm_virtual_key_ref"],
            mlflow_run_id=run.get("mlflow_run_id"),
            mlflow_trace_id=run.get("mlflow_trace_id"),
        )

        try:
            entrypoint = load_runtime_entrypoint(self.prototypes_root / run["prototype_name"])
            runtime = _ScopedPlatformRuntime(PlatformRuntimeAdapter(self.store))
            with platform_context(deps), platform_runtime(runtime):
                try:
                    result = entrypoint(message, deps)
                    if isawaitable(result):
                        result = await result
                finally:
                    runtime.deactivate()
            assistant_message = redact_sensitive_text(str(result))
            assistant_message_id = self.store.insert_message(
                {
                    "role": "assistant",
                    "prototype_run_id": run_id,
                    "content_redacted": assistant_message,
                    "metadata_snapshot": {"model_call_id": model_call_id},
                    "status": "succeeded",
                }
            )
            self.store.update_model_call_status(model_call_id, "succeeded")
            self.store.update_run_status(run_id, "succeeded")
            self.store.insert_audit_event(
                {
                    "event_type": "prototype_run.message_executed",
                    "prototype_name": run["prototype_name"],
                    "prototype_namespace": run["prototype_namespace"],
                    "prototype_version_id": run["prototype_version_id"],
                    "prototype_run_id": run_id,
                    "actor_id": run["actor_id"],
                    "trace_id": run["trace_id"],
                    "environment": run["environment"],
                    "status": "succeeded",
                    "metadata_snapshot": {
                        "schema_version": "1",
                        "user_message_id": user_message_id,
                        "assistant_message_id": assistant_message_id,
                        "model_call_id": model_call_id,
                    },
                }
            )
            return {
                "prototype_run_id": run_id,
                "message_id": assistant_message_id,
                "assistant_message": assistant_message,
                "model_call_id": model_call_id,
                "status": "succeeded",
            }
        except PlatformError as exc:
            self.store.update_model_call_status(model_call_id, "failed", exc.error_code)
            self.store.update_run_status(run_id, "failed", error_code=exc.error_code)
            exc.audit_event_id = self._insert_message_failed_audit(run, run_id, model_call_id, exc.error_code)
            raise
        except Exception as exc:
            self.store.update_model_call_status(model_call_id, "failed", "RUNTIME_ERROR")
            self.store.update_run_status(run_id, "failed", error_code="RUNTIME_ERROR")
            audit_event_id = self._insert_message_failed_audit(run, run_id, model_call_id, "RUNTIME_ERROR")
            raise PlatformError(
                error_code="RUNTIME_ERROR",
                message="Prototype runtime execution failed",
                component="runs",
                retryable=True,
                prototype_namespace=run["prototype_namespace"],
                prototype_run_id=run_id,
                trace_id=run["trace_id"],
                audit_event_id=audit_event_id,
            ) from exc

    def read_run(self, run_id: str) -> dict[str, object]:
        run = self._run(run_id)
        audit_events = self.store.audit_events_for_run(run_id)
        return {
            "prototype_run_id": run["prototype_run_id"],
            "trace_id": run["trace_id"],
            "prototype_name": run["prototype_name"],
            "prototype_namespace": run["prototype_namespace"],
            "prototype_version_id": run["prototype_version_id"],
            "actor_id": run["actor_id"],
            "session_id": run["session_id"],
            "model_alias": run["model_alias"],
            "status": run["status"],
            "error_code": run["error_code"],
            "messages": self.store.messages_for_run(run_id),
            "model_calls": self.store.model_calls_for_run(run_id),
            "tool_calls": self.store.tool_calls_for_run(run_id),
            "service_actions": self.store.service_actions_for_run(run_id),
            "service_action_decisions": self.store.service_action_decisions_for_run(run_id),
            "feedback_events": self.store.feedback_events_for_run(run_id),
            "audit_events": audit_events,
            "audit_event_ids": [event["audit_event_id"] for event in audit_events],
        }

    def _insert_message_failed_audit(
        self,
        run: dict[str, Any],
        run_id: str,
        model_call_id: str,
        error_code: str,
    ) -> str:
        return self.store.insert_audit_event(
            {
                "event_type": "prototype_run.message_failed",
                "prototype_name": run["prototype_name"],
                "prototype_namespace": run["prototype_namespace"],
                "prototype_version_id": run["prototype_version_id"],
                "prototype_run_id": run_id,
                "actor_id": run["actor_id"],
                "trace_id": run["trace_id"],
                "environment": run["environment"],
                "status": "failed",
                "error_code": error_code,
                "metadata_snapshot": {"schema_version": "1", "model_call_id": model_call_id},
            }
        )

    def _active_prototype(self, name: str) -> dict[str, Any]:
        prototype = self.store.active_prototype(name)
        if not prototype or not prototype.get("enabled", True) or not prototype.get("active_version_id"):
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype is not available for runs",
                component="runs",
                retryable=False,
                details={"prototype_name": name},
            )
        return prototype

    def _ensure_chat_permission(self, prototype_name: str, actor_id: str) -> None:
        if self.store.actor_has_permission(prototype_name, actor_id, "chat"):
            return
        raise PlatformError(
            error_code="POLICY_DENIED",
            message="Actor is not allowed to chat with this prototype",
            component="runs",
            retryable=False,
            details={"prototype_name": prototype_name, "actor_id": actor_id, "permission": "chat"},
        )

    def _ensure_actor_exists(self, actor_id: str) -> None:
        if self.store.owner_exists(actor_id):
            return
        raise PlatformError(
            error_code="AUTH_DENIED",
            message="Actor is unknown",
            component="runs",
            retryable=False,
            details={"actor_id": actor_id},
        )

    def _active_version(
        self,
        prototype: dict[str, Any],
        prototype_version_id: str | None,
    ) -> dict[str, Any]:
        version_id = prototype_version_id or prototype["active_version_id"]
        version = self.store.version_by_id(version_id)
        if not version or version.get("status") != "active":
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype active version is not available for runs",
                component="runs",
                retryable=False,
                details={"prototype_name": prototype["name"], "prototype_version_id": version_id},
            )
        if version.get("prototype_name") != prototype["name"]:
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype version does not belong to prototype",
                component="runs",
                retryable=False,
                details={"prototype_name": prototype["name"], "prototype_version_id": version_id},
            )
        return version

    def _run(self, run_id: str) -> dict[str, Any]:
        run = self.store.run_by_id(run_id)
        if run is None:
            raise PlatformError(
                error_code="NOT_FOUND",
                message="Prototype run was not found",
                component="runs",
                retryable=False,
                details={"prototype_run_id": run_id},
            )
        return run


class _ScopedPlatformRuntime:
    def __init__(self, runtime: PlatformRuntimeAdapter) -> None:
        self._runtime = runtime
        self._active = True

    def deactivate(self) -> None:
        self._active = False

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        self._ensure_active(deps)
        self._runtime.require_permission(deps, permission)

    def current_user(self, deps: PlatformDeps):
        self._ensure_active(deps)
        return self._runtime.current_user(deps)

    def database(self, name: str, deps: PlatformDeps) -> Any:
        self._ensure_active(deps)
        return _ScopedRuntimeResource(self, self._runtime.database(name, deps), deps)

    def service(self, name: str, deps: PlatformDeps) -> Any:
        self._ensure_active(deps)
        return _ScopedRuntimeResource(self, self._runtime.service(name, deps), deps)

    def record_feedback(
        self,
        feedback: Mapping[str, Any],
        deps: PlatformDeps | None = None,
    ) -> dict[str, object]:
        self._ensure_active(deps)
        return self._runtime.record_feedback(feedback, deps)

    def _ensure_active(self, deps: PlatformDeps | None = None) -> None:
        if self._active:
            return
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="Platform runtime context is no longer active",
            component="runs",
            retryable=False,
            prototype_namespace=deps.prototype_namespace if deps is not None else None,
            prototype_run_id=deps.prototype_run_id if deps is not None else None,
            trace_id=deps.trace_id if deps is not None else None,
        )


class _ScopedRuntimeResource:
    def __init__(
        self,
        scope: _ScopedPlatformRuntime,
        resource: Any,
        deps: PlatformDeps,
    ) -> None:
        self._scope = scope
        self._resource = resource
        self._entered_resource: Any | None = None
        self._deps = deps

    async def __aenter__(self) -> _ScopedRuntimeResource:
        self._scope._ensure_active(self._deps)
        enter = getattr(self._resource, "__aenter__", None)
        if enter is None:
            self._entered_resource = self._resource
            return self
        entered = enter()
        self._entered_resource = await entered if isawaitable(entered) else entered
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        resource = self._entered_resource or self._resource
        exit_ = getattr(resource, "__aexit__", None)
        if exit_ is None:
            return None
        result = exit_(exc_type, exc, tb)
        if isawaitable(result):
            await result
        return None

    def __getattr__(self, name: str) -> Any:
        resource = self._entered_resource or self._resource
        attr = getattr(resource, name)
        if not callable(attr):
            self._scope._ensure_active(self._deps)
            return attr

        def checked_call(*args: object, **kwargs: object) -> Any:
            self._scope._ensure_active(self._deps)
            result = attr(*args, **kwargs)
            if isawaitable(result):
                return self._checked_awaitable(result)
            return result

        return checked_call

    async def _checked_awaitable(self, awaitable: Any) -> Any:
        try:
            self._scope._ensure_active(self._deps)
        except Exception:
            close = getattr(awaitable, "close", None)
            if callable(close):
                close()
            raise
        return await awaitable
