from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from inspect import iscoroutinefunction
from typing import Any, ParamSpec, TypeVar, cast, overload

from platform_sdk.context import PlatformDeps
from platform_sdk.errors import PlatformError
from platform_sdk.runtime import (
    PlatformActor,
    deps_from_call,
    require_deps,
    require_runtime,
)


P = ParamSpec("P")
R = TypeVar("R")


@overload
def requires_auth(func: Callable[P, R]) -> Callable[P, R]: ...


@overload
def requires_auth(*, permission: str = "chat") -> Callable[[Callable[P, R]], Callable[P, R]]: ...


def requires_auth(
    func: Callable[P, R] | None = None,
    *,
    permission: str = "chat",
) -> Callable[P, R] | Callable[[Callable[P, R]], Callable[P, R]]:
    def decorator(target: Callable[P, R]) -> Callable[P, R]:
        if iscoroutinefunction(target):

            @wraps(target)
            async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> Any:
                deps = _require_call_deps(args, kwargs)
                require_runtime().require_permission(deps, permission)
                return await target(*args, **kwargs)

            return cast(Callable[P, R], async_wrapper)

        @wraps(target)
        def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            deps = _require_call_deps(args, kwargs)
            require_runtime().require_permission(deps, permission)
            return target(*args, **kwargs)

        return sync_wrapper

    if func is None:
        return decorator

    return decorator(func)


def current_user(ctx: object | None = None) -> PlatformActor:
    deps = require_deps(ctx)
    return require_runtime().current_user(deps)


def _require_call_deps(args: tuple[Any, ...], kwargs: dict[str, Any]) -> PlatformDeps:
    deps = deps_from_call(args, kwargs)
    if deps is None or not deps.actor_id:
        raise PlatformError(
            error_code="AUTH_REQUIRED",
            message="PlatformDeps with actor_id is required for authenticated SDK calls",
            component="platform_sdk",
            retryable=False,
            prototype_namespace=deps.prototype_namespace if deps is not None else None,
            prototype_run_id=deps.prototype_run_id if deps is not None else None,
            trace_id=deps.trace_id if deps is not None else None,
        )
    return deps
