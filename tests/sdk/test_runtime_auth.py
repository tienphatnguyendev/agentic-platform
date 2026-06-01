from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from platform_sdk import (
    PlatformActor,
    PlatformDeps,
    current_user,
    platform_context,
    platform_runtime,
    requires_auth,
)
from platform_sdk.errors import PlatformError


def _deps() -> PlatformDeps:
    return PlatformDeps(
        prototype_run_id="run_123",
        trace_id="trace_123",
        prototype_namespace="support.local.support_agent",
        prototype_version_id="version_123",
        environment="dev",
        actor_id="local_builder",
        session_id="session_123",
        model_alias="support.fast",
        permission_snapshot_id="perm_123",
        litellm_virtual_key_ref="env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
    )


class FakeRuntime:
    def __init__(self, *, deny: bool = False) -> None:
        self.deny = deny
        self.permissions: list[tuple[str, str]] = []

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        self.permissions.append((deps.actor_id, permission))
        if self.deny:
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Permission denied",
                component="platform_sdk",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
            )

    def current_user(self, deps: PlatformDeps) -> PlatformActor:
        return PlatformActor(
            actor_id=deps.actor_id,
            display_name="Local Builder",
            role="builder",
        )

    def database(self, name: str, deps: PlatformDeps) -> object:
        raise AssertionError("database should not be used")

    def service(self, name: str, deps: PlatformDeps) -> object:
        raise AssertionError("service should not be used")

    def record_feedback(
        self,
        feedback: Mapping[str, Any],
        deps: PlatformDeps | None = None,
    ) -> dict[str, object]:
        raise AssertionError("feedback should not be used")


def test_requires_auth_allows_entrypoint_with_platform_deps() -> None:
    runtime = FakeRuntime()

    @requires_auth
    async def run_chat(message: str, deps: PlatformDeps) -> str:
        return f"ok:{message}:{deps.actor_id}"

    with platform_runtime(runtime):
        result = asyncio.run(run_chat("hello", _deps()))

    assert result == "ok:hello:local_builder"
    assert runtime.permissions == [("local_builder", "chat")]


def test_requires_auth_allows_pydantic_ai_run_context() -> None:
    runtime = FakeRuntime()
    ctx = RunContext(deps=_deps(), model=TestModel(), usage=RunUsage())

    @requires_auth(permission="tool")
    async def tool(ctx: RunContext[PlatformDeps], issue: str) -> str:
        actor = current_user(ctx)
        return f"{issue}:{actor.actor_id}:{actor.role}"

    with platform_runtime(runtime):
        result = asyncio.run(tool(ctx, "refund"))

    assert result == "refund:local_builder:builder"
    assert runtime.permissions == [("local_builder", "tool")]


def test_requires_auth_uses_active_platform_context() -> None:
    runtime = FakeRuntime()

    @requires_auth
    def run_chat(message: str) -> str:
        actor = current_user()
        return f"ok:{message}:{actor.actor_id}"

    with platform_context(_deps()), platform_runtime(runtime):
        result = run_chat("hello")

    assert result == "ok:hello:local_builder"
    assert runtime.permissions == [("local_builder", "chat")]


def test_requires_auth_missing_deps_raises_auth_required() -> None:
    runtime = FakeRuntime()

    @requires_auth
    async def run_chat(message: str) -> str:
        return f"ok:{message}"

    with platform_runtime(runtime):
        with pytest.raises(PlatformError) as exc:
            asyncio.run(run_chat("hello"))

    assert exc.value.error_code == "AUTH_REQUIRED"
    assert exc.value.component == "platform_sdk"


def test_requires_auth_runtime_denial_preserves_auth_denied() -> None:
    runtime = FakeRuntime(deny=True)

    @requires_auth
    async def run_chat(message: str, deps: PlatformDeps) -> str:
        return f"ok:{message}:{deps.actor_id}"

    with platform_runtime(runtime):
        with pytest.raises(PlatformError) as exc:
            asyncio.run(run_chat("hello", _deps()))

    assert exc.value.error_code == "AUTH_DENIED"
    assert exc.value.prototype_run_id == "run_123"
    assert runtime.permissions == [("local_builder", "chat")]


def test_current_user_requires_runtime_context() -> None:
    with platform_context(_deps()):
        with pytest.raises(PlatformError) as exc:
            current_user()

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert exc.value.component == "platform_sdk"
