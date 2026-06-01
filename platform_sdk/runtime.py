from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict

from platform_sdk.context import PlatformDeps, current_deps
from platform_sdk.errors import PlatformError


class PlatformActor(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    display_name: str
    role: str


@runtime_checkable
class PlatformRuntime(Protocol):
    def require_permission(self, deps: PlatformDeps, permission: str) -> None: ...

    def current_user(self, deps: PlatformDeps) -> PlatformActor: ...

    def database(self, name: str, deps: PlatformDeps) -> Any: ...

    def service(self, name: str, deps: PlatformDeps) -> Any: ...

    def record_feedback(
        self,
        feedback: Mapping[str, Any],
        deps: PlatformDeps | None = None,
    ) -> dict[str, object]: ...


_current_runtime: ContextVar[PlatformRuntime | None] = ContextVar(
    "platform_runtime",
    default=None,
)


def current_runtime() -> PlatformRuntime | None:
    return _current_runtime.get()


@contextmanager
def platform_runtime(runtime: PlatformRuntime) -> Iterator[PlatformRuntime]:
    token = _current_runtime.set(runtime)
    try:
        yield runtime
    finally:
        _current_runtime.reset(token)


def deps_from_context_object(ctx: object | None) -> PlatformDeps | None:
    if isinstance(ctx, PlatformDeps):
        return ctx

    deps = getattr(ctx, "deps", None)
    if isinstance(deps, PlatformDeps):
        return deps

    return None


def deps_from_call(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> PlatformDeps | None:
    for arg in args:
        deps = deps_from_context_object(arg)
        if deps is not None:
            return deps

    for key in ("deps", "ctx", "context"):
        if key in kwargs:
            deps = deps_from_context_object(kwargs[key])
            if deps is not None:
                return deps

    return current_deps()


def require_deps(ctx: object | None = None) -> PlatformDeps:
    deps = deps_from_context_object(ctx) or current_deps()
    if deps is None or not deps.actor_id:
        raise _auth_required_error(deps)
    return deps


def require_runtime() -> PlatformRuntime:
    runtime = current_runtime()
    if runtime is None:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="Platform runtime context is required",
            component="platform_sdk",
            retryable=False,
        )
    return runtime


def _auth_required_error(deps: PlatformDeps | None = None) -> PlatformError:
    return PlatformError(
        error_code="AUTH_REQUIRED",
        message="PlatformDeps with actor_id is required for authenticated SDK calls",
        component="platform_sdk",
        retryable=False,
        prototype_namespace=deps.prototype_namespace if deps is not None else None,
        prototype_run_id=deps.prototype_run_id if deps is not None else None,
        trace_id=deps.trace_id if deps is not None else None,
    )
