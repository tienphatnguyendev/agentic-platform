from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from platform_sdk import PlatformDeps, get_database, get_service, platform_runtime, record_feedback
from platform_sdk.runtime import PlatformActor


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


class FakeDatabase:
    async def __aenter__(self) -> FakeDatabase:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def vector_search(self, query: str, limit: int = 5) -> list[str]:
        return [f"{query}:{limit}"]


class FakeService:
    async def __aenter__(self) -> FakeService:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def create_issue(self, issue: str, priority: str) -> dict[str, str]:
        return {"issue": issue, "priority": priority, "status": "proposed"}


class FakeRuntime:
    def __init__(self) -> None:
        self.databases: list[tuple[str, str]] = []
        self.services: list[tuple[str, str]] = []
        self.feedback: list[Mapping[str, Any]] = []

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        return None

    def current_user(self, deps: PlatformDeps) -> PlatformActor:
        raise AssertionError("current_user should not be used")

    def database(self, name: str, deps: PlatformDeps) -> FakeDatabase:
        self.databases.append((name, deps.prototype_run_id))
        return FakeDatabase()

    def service(self, name: str, deps: PlatformDeps) -> FakeService:
        self.services.append((name, deps.prototype_run_id))
        return FakeService()

    def record_feedback(
        self,
        feedback: Mapping[str, Any],
        deps: PlatformDeps | None = None,
    ) -> dict[str, object]:
        self.feedback.append(feedback)
        return {"feedback_event_id": "feedback_123", "rating": feedback["rating"]}


def test_get_database_delegates_to_active_runtime() -> None:
    runtime = FakeRuntime()

    async def run() -> list[str]:
        with platform_runtime(runtime):
            async with get_database("support-kb", ctx=_deps()) as database:
                return await database.vector_search("refund", limit=3)

    result = asyncio.run(run())

    assert result == ["refund:3"]
    assert runtime.databases == [("support-kb", "run_123")]


def test_get_service_delegates_to_active_runtime() -> None:
    runtime = FakeRuntime()

    async def run() -> dict[str, str]:
        with platform_runtime(runtime):
            async with get_service("jira", ctx=_deps()) as service:
                return await service.create_issue("refund failed", priority="high")

    result = asyncio.run(run())

    assert result == {
        "issue": "refund failed",
        "priority": "high",
        "status": "proposed",
    }
    assert runtime.services == [("jira", "run_123")]


def test_record_feedback_delegates_to_active_runtime() -> None:
    runtime = FakeRuntime()

    with platform_runtime(runtime):
        result = record_feedback({"rating": "thumbs_up"}, ctx=_deps())

    assert result["feedback_event_id"] == "feedback_123"
    assert runtime.feedback == [{"rating": "thumbs_up"}]
