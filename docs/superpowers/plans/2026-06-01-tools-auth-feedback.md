# Tools Auth Feedback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Milestone 3 so the local testbench works as a chat playground with governed auth, declared connector tools, fake proposed writes, local feedback, and eval-candidate marking.

**Architecture:** Keep builder code inside `platform_sdk` and `prototypes/`, but keep platform decisions inside the Platform API process. `RunService` installs both `PlatformDeps` and an API-owned runtime adapter before invoking prototype code; SDK helpers delegate auth, connectors, proposed actions, and feedback to that adapter. Supabase remains the local workflow truth for tool calls, service actions, decisions, feedback, and audit evidence.

**Tech Stack:** Python 3.11, FastAPI, Pydantic v2, Pydantic AI 0.8.1, Supabase Python client, Streamlit, pytest, local Supabase migrations, existing `PlatformError` and redaction helpers.

---

## Scope Check

The approved spec covers one milestone: tools, auth, feedback, proposed-action decisions, and the chat playground. The plan does not implement the evaluation runner, dashboards, handoff bundles, real Slack/Jira writes, production identity, or vector database infrastructure.

## File Structure

Create or modify these files:

- `platform_sdk/runtime.py` - SDK-side runtime protocol, actor type, contextvar helpers, and deps extraction helpers.
- `platform_sdk/auth.py` - `requires_auth` decorator and `current_user()` helper.
- `platform_sdk/connectors.py` - `get_database()` and `get_service()` SDK helpers.
- `platform_sdk/feedback.py` - `record_feedback()` SDK helper.
- `platform_sdk/__init__.py` - exports the Milestone 3 SDK surface.
- `tests/sdk/test_runtime_auth.py` - SDK auth/runtime tests.
- `tests/sdk/test_connectors_feedback.py` - SDK connector and feedback delegation tests.
- `services/supabase/supabase/migrations/0003_tools_auth_feedback.sql` - schema for tool calls, service actions, decisions, feedback, and support KB documents.
- `services/supabase/supabase/seed.sql` - deterministic Slack mode and support KB rows.
- `tests/integration/test_tools_auth_feedback_supabase.py` - migration and live Supabase checks for new schema and seed data.
- `apps/api/storage/supabase_store.py` - storage helpers for declared tools, identities, tool calls, service actions, action decisions, feedback, and support KB search.
- `apps/api/services/platform_runtime.py` - API-owned runtime adapter and fake connector implementations.
- `tests/api/test_platform_runtime.py` - runtime adapter tests with an in-memory fake store.
- `apps/api/services/runs.py` - installs the runtime adapter and includes new evidence in run read models.
- `tests/api/test_run_api.py` - expands existing run tests for tool/action/feedback read models and runtime installation.
- `apps/api/schemas.py` - request schemas for action decisions, feedback, and eval-candidate marking.
- `apps/api/services/actions.py` - proposed-action decision service.
- `apps/api/services/feedback.py` - feedback and eval-candidate service.
- `apps/api/main.py` - new dependencies and routes.
- `tests/api/test_actions_feedback_api.py` - API route tests with fake services.
- `prototypes/support_agent/prototype.py` - auth-required entrypoint plus KB, Jira, and Slack Pydantic AI tools.
- `prototypes/support_agent/prototype.yaml` - declares `slack.notify` as `local_custom_event`.
- `tests/api/test_manifest.py` - manifest fixture updated for Slack local custom event.
- `apps/testbench/app.py` - Streamlit chat playground.
- `tests/testbench/test_chat_playground_contract.py` - lightweight UI source contract test.

## Task 1: SDK Runtime, Auth, Connectors, And Feedback Surface

**Files:**
- Create: `platform_sdk/runtime.py`
- Create: `platform_sdk/auth.py`
- Create: `platform_sdk/connectors.py`
- Create: `platform_sdk/feedback.py`
- Modify: `platform_sdk/__init__.py`
- Test: `tests/sdk/test_runtime_auth.py`
- Test: `tests/sdk/test_connectors_feedback.py`

- [ ] **Step 1: Write failing SDK auth tests**

Create `tests/sdk/test_runtime_auth.py`:

```python
from __future__ import annotations

import asyncio
from typing import Any

import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from platform_sdk import PlatformDeps, current_user, platform_context, requires_auth
from platform_sdk.errors import PlatformError
from platform_sdk.runtime import PlatformActor, platform_runtime


def _deps(**overrides: object) -> PlatformDeps:
    values = {
        "prototype_run_id": "run_123",
        "trace_id": "trace_123",
        "prototype_namespace": "support.local.support_agent",
        "prototype_version_id": "version_123",
        "environment": "dev",
        "actor_id": "local_builder",
        "session_id": "session_123",
        "model_alias": "support.fast",
        "permission_snapshot_id": "perm_123",
        "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
    }
    values.update(overrides)
    return PlatformDeps(**values)


class FakeRuntime:
    def __init__(self, *, deny: bool = False) -> None:
        self.deny = deny
        self.permissions: list[tuple[str, str]] = []

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        self.permissions.append((deps.actor_id, permission))
        if self.deny:
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor lacks local permission",
                component="fake_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
            )

    def current_user(self, deps: PlatformDeps) -> PlatformActor:
        return PlatformActor(actor_id=deps.actor_id, display_name="Local Builder", role="builder")

    def database(self, name: str, deps: PlatformDeps) -> Any:
        raise AssertionError("database is not used in auth tests")

    def service(self, name: str, deps: PlatformDeps) -> Any:
        raise AssertionError("service is not used in auth tests")

    def record_feedback(self, feedback: dict[str, Any], deps: PlatformDeps | None = None) -> dict[str, object]:
        raise AssertionError("feedback is not used in auth tests")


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
    async def create_ticket(ctx: RunContext[PlatformDeps], issue: str) -> dict[str, str]:
        return {"issue": issue, "actor_id": ctx.deps.actor_id}

    with platform_runtime(runtime):
        result = asyncio.run(create_ticket(ctx, "billing outage"))

    assert result == {"issue": "billing outage", "actor_id": "local_builder"}
    assert runtime.permissions == [("local_builder", "tool")]


def test_requires_auth_uses_active_platform_context() -> None:
    runtime = FakeRuntime()

    @requires_auth
    def read_current_actor() -> str:
        user = current_user()
        return user.actor_id

    with platform_context(_deps()), platform_runtime(runtime):
        assert read_current_actor() == "local_builder"


def test_requires_auth_missing_deps_raises_auth_required() -> None:
    @requires_auth
    async def run_without_deps() -> str:
        return "not reached"

    with pytest.raises(PlatformError) as exc:
        asyncio.run(run_without_deps())

    assert exc.value.error_code == "AUTH_REQUIRED"
    assert exc.value.component == "platform_sdk"


def test_requires_auth_runtime_denial_preserves_auth_denied() -> None:
    @requires_auth
    async def run_chat(message: str, deps: PlatformDeps) -> str:
        return message

    with platform_runtime(FakeRuntime(deny=True)):
        with pytest.raises(PlatformError) as exc:
            asyncio.run(run_chat("hello", _deps()))

    assert exc.value.error_code == "AUTH_DENIED"
    assert exc.value.prototype_run_id == "run_123"


def test_current_user_requires_runtime_context() -> None:
    with platform_context(_deps()):
        with pytest.raises(PlatformError) as exc:
            current_user()

    assert exc.value.error_code == "CONFIGURATION_ERROR"
```

- [ ] **Step 2: Write failing SDK connector and feedback tests**

Create `tests/sdk/test_connectors_feedback.py`:

```python
from __future__ import annotations

import asyncio
from typing import Any

from platform_sdk import PlatformDeps, get_database, get_service, record_feedback
from platform_sdk.runtime import platform_runtime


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
    async def __aenter__(self) -> "FakeDatabase":
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def vector_search(self, query: str, limit: int = 5) -> list[str]:
        return [f"{query}:{limit}"]


class FakeService:
    async def __aenter__(self) -> "FakeService":
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def create_issue(self, issue: str, priority: str) -> dict[str, str]:
        return {"issue": issue, "priority": priority, "status": "proposed"}


class FakeRuntime:
    def __init__(self) -> None:
        self.databases: list[tuple[str, str]] = []
        self.services: list[tuple[str, str]] = []
        self.feedback: list[dict[str, Any]] = []

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        return None

    def current_user(self, deps: PlatformDeps) -> object:
        raise AssertionError("current_user is not used in connector tests")

    def database(self, name: str, deps: PlatformDeps) -> FakeDatabase:
        self.databases.append((name, deps.prototype_run_id))
        return FakeDatabase()

    def service(self, name: str, deps: PlatformDeps) -> FakeService:
        self.services.append((name, deps.prototype_run_id))
        return FakeService()

    def record_feedback(self, feedback: dict[str, Any], deps: PlatformDeps | None = None) -> dict[str, object]:
        self.feedback.append(feedback)
        return {"feedback_event_id": "feedback_123", "rating": feedback["rating"]}


def test_get_database_delegates_to_active_runtime() -> None:
    async def run() -> list[str]:
        async with get_database("support-kb", ctx=_deps()) as db:
            return await db.vector_search("refund", limit=3)

    runtime = FakeRuntime()
    with platform_runtime(runtime):
        result = asyncio.run(run())

    assert result == ["refund:3"]
    assert runtime.databases == [("support-kb", "run_123")]


def test_get_service_delegates_to_active_runtime() -> None:
    async def run() -> dict[str, str]:
        async with get_service("jira", ctx=_deps()) as jira:
            return await jira.create_issue("billing outage", "high")

    runtime = FakeRuntime()
    with platform_runtime(runtime):
        result = asyncio.run(run())

    assert result == {"issue": "billing outage", "priority": "high", "status": "proposed"}
    assert runtime.services == [("jira", "run_123")]


def test_record_feedback_delegates_to_active_runtime() -> None:
    runtime = FakeRuntime()

    with platform_runtime(runtime):
        result = record_feedback({"rating": "thumbs_up"}, ctx=_deps())

    assert result == {"feedback_event_id": "feedback_123", "rating": "thumbs_up"}
    assert runtime.feedback == [{"rating": "thumbs_up"}]
```

- [ ] **Step 3: Run SDK tests to verify they fail**

Run:

```bash
uv run pytest tests/sdk/test_runtime_auth.py tests/sdk/test_connectors_feedback.py -v
```

Expected: FAIL with import errors for `platform_sdk.runtime`, `requires_auth`, `get_database`, `get_service`, `record_feedback`, and `current_user`.

- [ ] **Step 4: Implement SDK runtime primitives**

Create `platform_sdk/runtime.py`:

```python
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
    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        raise NotImplementedError

    def current_user(self, deps: PlatformDeps) -> PlatformActor:
        raise NotImplementedError

    def database(self, name: str, deps: PlatformDeps) -> Any:
        raise NotImplementedError

    def service(self, name: str, deps: PlatformDeps) -> Any:
        raise NotImplementedError

    def record_feedback(self, feedback: Mapping[str, Any], deps: PlatformDeps | None = None) -> dict[str, object]:
        raise NotImplementedError


_current_runtime: ContextVar[PlatformRuntime | None] = ContextVar("platform_runtime", default=None)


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


def deps_from_call(args: tuple[object, ...], kwargs: Mapping[str, object]) -> PlatformDeps | None:
    for value in args:
        deps = deps_from_context_object(value)
        if deps is not None:
            return deps
    for key in ("deps", "ctx", "context"):
        deps = deps_from_context_object(kwargs.get(key))
        if deps is not None:
            return deps
    return current_deps()


def require_deps(ctx: object | None = None) -> PlatformDeps:
    deps = deps_from_context_object(ctx) or current_deps()
    if deps is None or not deps.actor_id:
        raise PlatformError(
            error_code="AUTH_REQUIRED",
            message="PlatformDeps with an actor is required",
            component="platform_sdk",
            retryable=False,
        )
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
```

- [ ] **Step 5: Implement SDK auth helpers**

Create `platform_sdk/auth.py`:

```python
from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from inspect import iscoroutinefunction
from typing import Any, TypeVar, overload

from platform_sdk.context import PlatformDeps
from platform_sdk.errors import PlatformError
from platform_sdk.runtime import PlatformActor, deps_from_call, require_deps, require_runtime


FuncT = TypeVar("FuncT", bound=Callable[..., Any])


def _ensure_authorized(deps: PlatformDeps | None, permission: str) -> PlatformDeps:
    if deps is None or not deps.actor_id:
        raise PlatformError(
            error_code="AUTH_REQUIRED",
            message="A signed-in local actor is required",
            component="platform_sdk",
            retryable=False,
        )
    runtime = require_runtime()
    runtime.require_permission(deps, permission)
    return deps


@overload
def requires_auth(func: FuncT, /) -> FuncT:
    ...


@overload
def requires_auth(func: None = None, /, *, permission: str | None = None) -> Callable[[FuncT], FuncT]:
    ...


def requires_auth(func: FuncT | None = None, /, *, permission: str | None = None) -> FuncT | Callable[[FuncT], FuncT]:
    selected_permission = permission or "chat"

    def decorate(inner: FuncT) -> FuncT:
        if iscoroutinefunction(inner):

            @wraps(inner)
            async def async_wrapper(*args: object, **kwargs: object) -> object:
                _ensure_authorized(deps_from_call(args, kwargs), selected_permission)
                result = inner(*args, **kwargs)
                return await result

            return async_wrapper  # type: ignore[return-value]

        @wraps(inner)
        def sync_wrapper(*args: object, **kwargs: object) -> object:
            _ensure_authorized(deps_from_call(args, kwargs), selected_permission)
            return inner(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    if func is None:
        return decorate
    return decorate(func)


def current_user(ctx: object | None = None) -> PlatformActor:
    deps = require_deps(ctx)
    return require_runtime().current_user(deps)
```

- [ ] **Step 6: Implement SDK connector and feedback helpers**

Create `platform_sdk/connectors.py`:

```python
from __future__ import annotations

from typing import Any

from platform_sdk.runtime import require_deps, require_runtime


def get_database(name: str, *, ctx: object | None = None) -> Any:
    deps = require_deps(ctx)
    return require_runtime().database(name, deps)


def get_service(name: str, *, ctx: object | None = None) -> Any:
    deps = require_deps(ctx)
    return require_runtime().service(name, deps)
```

Create `platform_sdk/feedback.py`:

```python
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from platform_sdk.runtime import require_deps, require_runtime


def record_feedback(feedback: Mapping[str, Any], *, ctx: object | None = None) -> dict[str, object]:
    deps = require_deps(ctx)
    return require_runtime().record_feedback(feedback, deps)
```

Modify `platform_sdk/__init__.py`:

```python
from platform_sdk.auth import current_user, requires_auth
from platform_sdk.connectors import get_database, get_service
from platform_sdk.context import PlatformDeps, current_deps, platform_context, registration_dry_run_enabled
from platform_sdk.errors import PlatformError, redact_sensitive_text
from platform_sdk.feedback import record_feedback
from platform_sdk.models import platform_model
from platform_sdk.runtime import PlatformActor, current_runtime, platform_runtime

__all__ = [
    "PlatformActor",
    "PlatformDeps",
    "PlatformError",
    "current_deps",
    "current_runtime",
    "current_user",
    "get_database",
    "get_service",
    "platform_context",
    "platform_model",
    "platform_runtime",
    "record_feedback",
    "redact_sensitive_text",
    "registration_dry_run_enabled",
    "requires_auth",
]
```

- [ ] **Step 7: Run SDK tests**

Run:

```bash
uv run pytest tests/sdk/test_runtime_auth.py tests/sdk/test_connectors_feedback.py tests/sdk/test_platform_model.py tests/sdk/test_errors.py -v
```

Expected: PASS.

- [ ] **Step 8: Commit SDK surface**

Run:

```bash
git add platform_sdk tests/sdk
git commit -m "feat: add platform sdk auth runtime surface"
```

Expected: commit succeeds.

## Task 2: Supabase Schema And Seed Data For Tools And Feedback

**Files:**
- Create: `services/supabase/supabase/migrations/0003_tools_auth_feedback.sql`
- Modify: `services/supabase/supabase/seed.sql`
- Test: `tests/integration/test_tools_auth_feedback_supabase.py`

- [ ] **Step 1: Write failing migration and seed tests**

Create `tests/integration/test_tools_auth_feedback_supabase.py`:

```python
from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

import httpx
import pytest
from postgrest.exceptions import APIError
from supabase import Client, create_client


pytestmark = pytest.mark.supabase_live

ResponseT = TypeVar("ResponseT")
MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "services"
    / "supabase"
    / "supabase"
    / "migrations"
    / "0003_tools_auth_feedback.sql"
)

TABLE_COLUMNS = {
    "tool_calls": (
        "tool_call_id",
        "prototype_run_id",
        "connector_name",
        "connector_action",
        "tool_name",
        "tool_mode",
        "status",
        "input_snapshot",
        "output_snapshot",
    ),
    "service_actions": (
        "service_action_id",
        "prototype_run_id",
        "connector_name",
        "connector_action",
        "tool_call_id",
        "status",
        "payload_snapshot",
    ),
    "service_action_decisions": (
        "service_action_decision_id",
        "service_action_id",
        "reviewer_actor_id",
        "decision",
        "reason_redacted",
        "audit_event_id",
    ),
    "feedback_events": (
        "feedback_event_id",
        "prototype_run_id",
        "message_id",
        "rating",
        "comment_redacted",
        "is_eval_candidate",
        "metadata_snapshot",
    ),
    "support_kb_documents": ("document_id", "title", "body", "tags", "enabled"),
}


def _supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for live Supabase tests")
    return create_client(url, key)


def _execute_or_skip(operation: Callable[[], ResponseT], resource: str) -> ResponseT:
    try:
        return operation()
    except httpx.RequestError as exc:
        pytest.skip(f"local Supabase unavailable while querying {resource}: {exc}")
    except APIError as exc:
        if exc.code in {"PGRST000", "PGRST001", "PGRST002"}:
            pytest.skip(f"local Supabase unavailable while querying {resource}: {exc.message}")
        raise


def test_migration_defines_tools_auth_feedback_tables() -> None:
    sql = MIGRATION_PATH.read_text()

    for table in TABLE_COLUMNS:
        assert f"create table if not exists {table}" in sql
        assert f"alter table {table} enable row level security;" in sql

    assert "status in ('attempted', 'succeeded', 'failed', 'denied')" in sql
    assert "status in ('proposed', 'confirmed_local_only', 'rejected', 'expired', 'failed')" in sql
    assert "decision in ('confirm_local_only', 'reject')" in sql
    assert "rating in ('thumbs_up', 'thumbs_down', 'neutral')" in sql


def test_tools_auth_feedback_tables_exist() -> None:
    client = _supabase()

    for table, columns in TABLE_COLUMNS.items():
        response = _execute_or_skip(
            lambda table=table, columns=columns: client.table(table).select(",".join(columns)).limit(1).execute(),
            table,
        )
        assert response.data == [] or isinstance(response.data, list)


def test_seed_data_contains_support_kb_and_slack_local_event() -> None:
    client = _supabase()

    kb = _execute_or_skip(
        lambda: client.table("support_kb_documents").select("document_id,title,enabled").eq("enabled", True).execute(),
        "support_kb_documents",
    )
    slack = _execute_or_skip(
        lambda: (
            client.table("connectors")
            .select("connector_name,connector_mode,enabled")
            .eq("connector_name", "slack")
            .execute()
        ),
        "connectors",
    )

    assert len(kb.data) >= 3
    assert slack.data == [{"connector_name": "slack", "connector_mode": "local_custom_event", "enabled": True}]
```

- [ ] **Step 2: Run migration tests to verify they fail**

Run:

```bash
uv run pytest tests/integration/test_tools_auth_feedback_supabase.py::test_migration_defines_tools_auth_feedback_tables -v
```

Expected: FAIL because `0003_tools_auth_feedback.sql` does not exist.

- [ ] **Step 3: Add migration**

Create `services/supabase/supabase/migrations/0003_tools_auth_feedback.sql`:

```sql
create table if not exists tool_calls (
  tool_call_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  environment text not null default 'dev',
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  tool_name text not null,
  tool_mode text not null check (tool_mode in ('read', 'proposed_write', 'local_custom_event')),
  status text not null check (status in ('attempted', 'succeeded', 'failed', 'denied')),
  error_code text,
  input_snapshot jsonb not null default '{}'::jsonb,
  output_snapshot jsonb not null default '{}'::jsonb,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

create table if not exists service_actions (
  service_action_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  environment text not null default 'dev',
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  tool_call_id text references tool_calls(tool_call_id),
  status text not null check (status in ('proposed', 'confirmed_local_only', 'rejected', 'expired', 'failed')),
  action_summary text not null,
  payload_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

create table if not exists service_action_decisions (
  service_action_decision_id text primary key,
  service_action_id text not null references service_actions(service_action_id),
  reviewer_actor_id text not null references local_identities(actor_id),
  decision text not null check (decision in ('confirm_local_only', 'reject')),
  reason_redacted text,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  audit_event_id text references audit_events(audit_event_id),
  created_at timestamptz not null default now()
);

create table if not exists feedback_events (
  feedback_event_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  environment text not null default 'dev',
  message_id text references chat_messages(message_id),
  rating text not null check (rating in ('thumbs_up', 'thumbs_down', 'neutral')),
  comment_redacted text,
  is_eval_candidate boolean not null default false,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

create table if not exists support_kb_documents (
  document_id text primary key,
  title text not null,
  body text not null,
  tags text[] not null default '{}',
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

alter table tool_calls enable row level security;
alter table service_actions enable row level security;
alter table service_action_decisions enable row level security;
alter table feedback_events enable row level security;
alter table support_kb_documents enable row level security;

create index if not exists idx_tool_calls_run
  on tool_calls (prototype_run_id, started_at);

create index if not exists idx_tool_calls_connector
  on tool_calls (prototype_version_id, connector_name, connector_action);

create index if not exists idx_service_actions_run
  on service_actions (prototype_run_id, created_at);

create index if not exists idx_service_actions_status
  on service_actions (status, created_at);

create index if not exists idx_service_action_decisions_action
  on service_action_decisions (service_action_id, created_at);

create index if not exists idx_feedback_events_run
  on feedback_events (prototype_run_id, created_at);

create index if not exists idx_feedback_events_eval_candidate
  on feedback_events (is_eval_candidate, created_at);

create index if not exists idx_support_kb_documents_enabled
  on support_kb_documents (enabled, created_at);
```

- [ ] **Step 4: Update seed data**

Modify the `connectors` insert in `services/supabase/supabase/seed.sql` so Slack is seeded as a local custom event:

```sql
insert into connectors (connector_name, connector_kind, connector_mode, enabled) values
  ('prototype-store', 'database', 'read', true),
  ('support-kb', 'database', 'read', true),
  ('jira', 'service', 'proposed_write', true),
  ('slack', 'service', 'local_custom_event', true)
on conflict (connector_name) do update set
  connector_kind = excluded.connector_kind,
  connector_mode = excluded.connector_mode,
  enabled = excluded.enabled;
```

Modify the `prototype_connectors` insert so Slack uses `local_custom_event`:

```sql
insert into prototype_connectors (prototype_name, connector_name, connector_action, mode) values
  ('support_agent', 'support-kb', 'search', 'read'),
  ('support_agent', 'jira', 'create_ticket', 'proposed_write'),
  ('support_agent', 'prototype-store', 'read_state', 'read'),
  ('support_agent', 'slack', 'notify', 'local_custom_event')
on conflict do nothing;
```

Append deterministic support KB rows:

```sql
insert into support_kb_documents (document_id, title, body, tags, enabled) values
  (
    'support_kb_refunds',
    'Refund policy',
    'Refunds are available for eligible orders within 30 days. Delayed orders can be reviewed by support before a refund is promised.',
    array['refunds', 'orders'],
    true
  ),
  (
    'support_kb_password_reset',
    'Password reset',
    'Customers can reset passwords from account settings. Support should never ask for a password or secret token.',
    array['account', 'password'],
    true
  ),
  (
    'support_kb_billing_outage',
    'Billing outage handling',
    'Billing outages should be acknowledged, tracked with a high priority ticket, and followed by a status update when resolved.',
    array['billing', 'outage'],
    true
  )
on conflict (document_id) do update set
  title = excluded.title,
  body = excluded.body,
  tags = excluded.tags,
  enabled = excluded.enabled;
```

- [ ] **Step 5: Run static migration tests**

Run:

```bash
uv run pytest tests/integration/test_tools_auth_feedback_supabase.py::test_migration_defines_tools_auth_feedback_tables -v
```

Expected: PASS.

- [ ] **Step 6: Commit schema changes**

Run:

```bash
git add services/supabase/supabase/migrations/0003_tools_auth_feedback.sql services/supabase/supabase/seed.sql tests/integration/test_tools_auth_feedback_supabase.py
git commit -m "feat: add tools auth feedback schema"
```

Expected: commit succeeds.

## Task 3: Storage Helpers And API Runtime Adapter

**Files:**
- Modify: `apps/api/storage/supabase_store.py`
- Create: `apps/api/services/platform_runtime.py`
- Test: `tests/api/test_platform_runtime.py`

- [ ] **Step 1: Write failing runtime adapter tests**

Create `tests/api/test_platform_runtime.py`:

```python
from __future__ import annotations

import asyncio
from typing import Any

import pytest

from apps.api.services.platform_runtime import PlatformRuntimeAdapter
from platform_sdk import PlatformDeps
from platform_sdk.errors import PlatformError


def _deps(**overrides: object) -> PlatformDeps:
    values = {
        "prototype_run_id": "run_123",
        "trace_id": "trace_123",
        "prototype_namespace": "support.local.support_agent",
        "prototype_version_id": "version_123",
        "environment": "dev",
        "actor_id": "local_builder",
        "session_id": "session_123",
        "model_alias": "support.fast",
        "permission_snapshot_id": "perm_123",
        "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
    }
    values.update(overrides)
    return PlatformDeps(**values)


class FakeStore:
    def __init__(self) -> None:
        self.tool_calls: list[dict[str, Any]] = []
        self.service_actions: list[dict[str, Any]] = []
        self.audit_events: list[dict[str, Any]] = []
        self.permissions = {("support_agent", "local_builder", "chat")}
        self.identities = {
            "local_builder": {"actor_id": "local_builder", "display_name": "Local Builder", "role": "builder"}
        }
        self.declared_tools = {
            ("version_123", "support-kb", "search"): {
                "prototype_name": "support_agent",
                "tool_name": "support-kb.search",
                "tool_kind": "database",
                "tool_mode": "read",
                "connector_name": "support-kb",
                "connector_action": "search",
            },
            ("version_123", "jira", "create_ticket"): {
                "prototype_name": "support_agent",
                "tool_name": "jira.create_ticket",
                "tool_kind": "service",
                "tool_mode": "proposed_write",
                "connector_name": "jira",
                "connector_action": "create_ticket",
            },
            ("version_123", "slack", "notify"): {
                "prototype_name": "support_agent",
                "tool_name": "slack.notify",
                "tool_kind": "service",
                "tool_mode": "local_custom_event",
                "connector_name": "slack",
                "connector_action": "notify",
            },
        }
        self.kb_rows = [
            {"document_id": "doc_1", "title": "Refund policy", "body": "Refunds are available within 30 days."}
        ]

    def active_prototype_by_namespace(self, namespace: str) -> dict[str, str]:
        return {"name": "support_agent", "namespace": namespace}

    def actor_by_id(self, actor_id: str) -> dict[str, str] | None:
        return self.identities.get(actor_id)

    def actor_has_permission(self, prototype_name: str, actor_id: str, permission: str) -> bool:
        return (prototype_name, actor_id, permission) in self.permissions

    def declared_tool(self, prototype_version_id: str, connector_name: str, connector_action: str):
        return self.declared_tools.get((prototype_version_id, connector_name, connector_action))

    def insert_tool_call(self, row: dict[str, Any]) -> str:
        tool_call_id = f"tool_call_{len(self.tool_calls) + 1}"
        self.tool_calls.append({"tool_call_id": tool_call_id, **row})
        return tool_call_id

    def update_tool_call_status(self, tool_call_id: str, status: str, error_code: str | None, output_snapshot: dict[str, Any]) -> None:
        row = next(item for item in self.tool_calls if item["tool_call_id"] == tool_call_id)
        row["status"] = status
        row["error_code"] = error_code
        row["output_snapshot"] = output_snapshot

    def insert_service_action(self, row: dict[str, Any]) -> str:
        service_action_id = f"service_action_{len(self.service_actions) + 1}"
        self.service_actions.append({"service_action_id": service_action_id, **row})
        return service_action_id

    def insert_audit_event(self, row: dict[str, Any]) -> str:
        audit_event_id = f"audit_{len(self.audit_events) + 1}"
        self.audit_events.append({"audit_event_id": audit_event_id, **row})
        return audit_event_id

    def search_support_kb(self, query: str, limit: int) -> list[dict[str, Any]]:
        return self.kb_rows[:limit]


def test_current_user_returns_redacted_actor() -> None:
    runtime = PlatformRuntimeAdapter(FakeStore())

    user = runtime.current_user(_deps())

    assert user.actor_id == "local_builder"
    assert user.display_name == "Local Builder"
    assert user.role == "builder"


def test_support_kb_search_records_tool_call() -> None:
    async def run() -> list[dict[str, object]]:
        async with runtime.database("support-kb", _deps()) as db:
            return await db.vector_search("refund sk-secret", limit=9)

    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    result = asyncio.run(run())

    assert result == [{"document_id": "doc_1", "title": "Refund policy", "body": "Refunds are available within 30 days."}]
    assert store.tool_calls[0]["tool_name"] == "support-kb.search"
    assert store.tool_calls[0]["status"] == "succeeded"
    assert store.tool_calls[0]["input_snapshot"]["query"] == "refund [REDACTED]"
    assert store.tool_calls[0]["input_snapshot"]["limit"] == 5


def test_jira_create_issue_records_proposed_action() -> None:
    async def run() -> dict[str, object]:
        async with runtime.service("jira", _deps()) as jira:
            return await jira.create_issue("billing outage sk-secret", "high")

    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    result = asyncio.run(run())

    assert result["status"] == "proposed"
    assert result["service_action_id"] == "service_action_1"
    assert store.service_actions[0]["status"] == "proposed"
    assert store.service_actions[0]["payload_snapshot"]["issue"] == "billing outage [REDACTED]"


def test_slack_notify_records_local_event_without_service_action() -> None:
    async def run() -> dict[str, object]:
        async with runtime.service("slack", _deps()) as slack:
            return await slack.notify("#support", "billing resolved")

    store = FakeStore()
    runtime = PlatformRuntimeAdapter(store)

    result = asyncio.run(run())

    assert result["status"] == "recorded_local_event"
    assert store.service_actions == []
    assert store.tool_calls[0]["tool_name"] == "slack.notify"
    assert store.audit_events[-1]["event_type"] == "connector.slack.local_event"


def test_undeclared_connector_fails_closed() -> None:
    runtime = PlatformRuntimeAdapter(FakeStore())

    with pytest.raises(PlatformError) as exc:
        runtime.service("crm", _deps())

    assert exc.value.error_code == "CONFIGURATION_ERROR"
```

- [ ] **Step 2: Run runtime adapter tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_platform_runtime.py -v
```

Expected: FAIL because `apps.api.services.platform_runtime` does not exist.

- [ ] **Step 3: Add storage helpers**

Modify `apps/api/storage/supabase_store.py` by adding these methods to `SupabasePlatformStore`:

```python
    def active_prototype_by_namespace(self, namespace: str) -> dict[str, Any] | None:
        response = self.client.table("prototypes").select("*").eq("namespace", namespace).limit(1).execute()
        return response.data[0] if response.data else None

    def actor_by_id(self, actor_id: str) -> dict[str, Any] | None:
        response = (
            self.client.table("local_identities")
            .select("actor_id,display_name,role")
            .eq("actor_id", actor_id)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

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
        words = {part.lower() for part in query.split() if part.strip()}
        rows = response.data or []
        ranked = [
            row
            for row in rows
            if not words
            or any(word in row["title"].lower() or word in row["body"].lower() for word in words)
        ]
        return ranked[:limit] or rows[:limit]

    def tool_calls_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("tool_calls")
            .select("tool_call_id,connector_name,connector_action,tool_name,tool_mode,status,error_code,input_snapshot,output_snapshot,started_at,completed_at")
            .eq("prototype_run_id", run_id)
            .order("started_at")
            .execute()
        )
        return response.data or []

    def service_actions_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("service_actions")
            .select("service_action_id,connector_name,connector_action,tool_call_id,status,action_summary,payload_snapshot,created_at,decided_at")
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
            .select("service_action_decision_id,service_action_id,reviewer_actor_id,decision,reason_redacted,metadata_snapshot,audit_event_id,created_at")
            .in_("service_action_id", action_ids)
            .order("created_at")
            .execute()
        )
        return response.data or []

    def feedback_events_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("feedback_events")
            .select("feedback_event_id,message_id,rating,comment_redacted,is_eval_candidate,metadata_snapshot,created_at")
            .eq("prototype_run_id", run_id)
            .order("created_at")
            .execute()
        )
        return response.data or []
```

- [ ] **Step 4: Implement platform runtime adapter**

Create `apps/api/services/platform_runtime.py`:

```python
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from platform_sdk import PlatformDeps
from platform_sdk.errors import PlatformError, redact_sensitive_text
from platform_sdk.runtime import PlatformActor


MAX_KB_RESULTS = 5


def _snapshot(payload: Mapping[str, Any]) -> dict[str, Any]:
    redacted = {
        key: redact_sensitive_text(value) if isinstance(value, str) else value
        for key, value in payload.items()
    }
    return {"schema_version": "1", "redaction_status": "redacted", **redacted}


class PlatformRuntimeAdapter:
    def __init__(self, store: Any) -> None:
        self.store = store

    def require_permission(self, deps: PlatformDeps, permission: str) -> None:
        prototype = self._prototype(deps)
        actor = self.store.actor_by_id(deps.actor_id)
        if actor is None:
            self._audit(deps, "auth.denied", "denied", "AUTH_DENIED", {"permission": permission})
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor is unknown",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
            )
        if not self.store.actor_has_permission(prototype["name"], deps.actor_id, permission):
            self._audit(deps, "auth.denied", "denied", "AUTH_DENIED", {"permission": permission})
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Actor lacks local permission",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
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

    def record_feedback(self, feedback: Mapping[str, Any], deps: PlatformDeps | None = None) -> dict[str, object]:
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
                details={"rating": rating},
            )
        row = self._base_row(deps) | {
            "message_id": feedback.get("message_id"),
            "rating": rating,
            "comment_redacted": redact_sensitive_text(str(feedback.get("comment", ""))) or None,
            "is_eval_candidate": bool(feedback.get("is_eval_candidate", False)),
            "metadata_snapshot": _snapshot({"source": "sdk"}),
        }
        feedback_event_id = self.store.insert_feedback_event(row)
        audit_event_id = self._audit(deps, "feedback.recorded", "succeeded", None, {"feedback_event_id": feedback_event_id})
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
            self._audit(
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
                details={"connector_name": connector_name, "connector_action": connector_action},
            )
        if tool["tool_kind"] != expected_kind or tool["tool_mode"] != expected_mode:
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Connector declaration mode does not match requested operation",
                component="platform_runtime",
                retryable=False,
                prototype_namespace=deps.prototype_namespace,
                prototype_run_id=deps.prototype_run_id,
                trace_id=deps.trace_id,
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

    def update_tool_call(self, tool_call_id: str, status: str, error_code: str | None, output_snapshot: dict[str, Any]) -> None:
        self.store.update_tool_call_status(tool_call_id, status, error_code, output_snapshot)

    def _prototype(self, deps: PlatformDeps) -> dict[str, Any]:
        prototype = self.store.active_prototype_by_namespace(deps.prototype_namespace)
        if not prototype:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="Prototype namespace is unknown",
                component="platform_runtime",
                retryable=False,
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

    async def __aenter__(self) -> "SupportKnowledgeBaseConnector":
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
            return results
        except Exception as exc:
            self.runtime.update_tool_call(tool_call_id, "failed", "CONNECTOR_ERROR", _snapshot({"error": str(exc)}))
            raise PlatformError(
                error_code="CONNECTOR_ERROR",
                message="support-kb search failed",
                component="platform_runtime",
                retryable=True,
                prototype_namespace=self.deps.prototype_namespace,
                prototype_run_id=self.deps.prototype_run_id,
                trace_id=self.deps.trace_id,
            ) from exc


class FakeJiraService:
    def __init__(self, runtime: PlatformRuntimeAdapter, deps: PlatformDeps) -> None:
        self.runtime = runtime
        self.deps = deps

    async def __aenter__(self) -> "FakeJiraService":
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def create_issue(self, issue: str, priority: str) -> dict[str, object]:
        self.runtime.require_permission(self.deps, "chat")
        tool = self.runtime.check_declared_tool(self.deps, "jira", "create_ticket", "service", "proposed_write")
        payload = _snapshot({"issue": issue, "priority": priority})
        tool_call_id = self.runtime.insert_tool_call(self.deps, tool, payload)
        service_action_id = self.runtime.store.insert_service_action(
            self.runtime._base_row(self.deps)
            | {
                "connector_name": "jira",
                "connector_action": "create_ticket",
                "tool_call_id": tool_call_id,
                "status": "proposed",
                "action_summary": redact_sensitive_text(f"Create {priority} Jira ticket: {issue}"),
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
        return {
            "service_action_id": service_action_id,
            "status": "proposed",
            "connector_name": "jira",
            "connector_action": "create_ticket",
            "summary": redact_sensitive_text(f"Create {priority} Jira ticket: {issue}"),
        }


class FakeSlackService:
    def __init__(self, runtime: PlatformRuntimeAdapter, deps: PlatformDeps) -> None:
        self.runtime = runtime
        self.deps = deps

    async def __aenter__(self) -> "FakeSlackService":
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def notify(self, channel: str, message: str) -> dict[str, object]:
        tool = self.runtime.check_declared_tool(self.deps, "slack", "notify", "service", "local_custom_event")
        tool_call_id = self.runtime.insert_tool_call(self.deps, tool, _snapshot({"channel": channel, "message": message}))
        self.runtime.update_tool_call(tool_call_id, "succeeded", None, _snapshot({"status": "recorded_local_event"}))
        audit_event_id = self.runtime._audit(
            self.deps,
            "connector.slack.local_event",
            "succeeded",
            None,
            {"tool_call_id": tool_call_id, "channel": channel},
        )
        return {
            "tool_call_id": tool_call_id,
            "status": "recorded_local_event",
            "audit_event_id": audit_event_id,
        }
```

- [ ] **Step 5: Run runtime adapter tests**

Run:

```bash
uv run pytest tests/api/test_platform_runtime.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit runtime adapter**

Run:

```bash
git add apps/api/storage/supabase_store.py apps/api/services/platform_runtime.py tests/api/test_platform_runtime.py
git commit -m "feat: add platform runtime connector adapter"
```

Expected: commit succeeds.

## Task 4: Install Runtime Adapter During Runs And Expand Run Read Model

**Files:**
- Modify: `apps/api/services/runs.py`
- Modify: `tests/api/test_run_api.py`

- [ ] **Step 1: Add failing run read model test coverage**

Append to `MessageStore.__init__` in `tests/api/test_run_api.py`:

```python
        self.tool_calls = [
            {
                "tool_call_id": "tool_call_123",
                "connector_name": "support-kb",
                "connector_action": "search",
                "tool_name": "support-kb.search",
                "status": "succeeded",
            }
        ]
        self.service_actions = [
            {
                "service_action_id": "service_action_123",
                "connector_name": "jira",
                "connector_action": "create_ticket",
                "status": "proposed",
            }
        ]
        self.service_action_decisions = []
        self.feedback_events = [
            {
                "feedback_event_id": "feedback_123",
                "rating": "thumbs_up",
                "is_eval_candidate": True,
            }
        ]
```

Add these fake-store methods to `MessageStore`:

```python
    def active_prototype_by_namespace(self, namespace: str):
        assert namespace == "support.local.support_agent"
        return {"name": "support_agent", "namespace": namespace}

    def actor_by_id(self, actor_id: str):
        if actor_id == "local_builder":
            return {"actor_id": "local_builder", "display_name": "Local Builder", "role": "builder"}
        return None

    def tool_calls_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.tool_calls

    def service_actions_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.service_actions

    def service_action_decisions_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.service_action_decisions

    def feedback_events_for_run(self, run_id: str):
        assert run_id == "run_123"
        return self.feedback_events
```

Modify `FakeRunService.read_run()` so its returned dict includes:

```python
            "tool_calls": [
                {
                    "tool_call_id": "tool_call_123",
                    "connector_name": "support-kb",
                    "connector_action": "search",
                    "tool_name": "support-kb.search",
                    "status": "succeeded",
                }
            ],
            "service_actions": [
                {
                    "service_action_id": "service_action_123",
                    "connector_name": "jira",
                    "connector_action": "create_ticket",
                    "status": "proposed",
                }
            ],
            "service_action_decisions": [],
            "feedback_events": [
                {
                    "feedback_event_id": "feedback_123",
                    "rating": "thumbs_up",
                    "is_eval_candidate": True,
                }
            ],
```

Append assertions to `test_read_run_route`:

```python
    assert "tool_calls" in body
    assert "service_actions" in body
    assert "service_action_decisions" in body
    assert "feedback_events" in body
```

Add a service-level test:

```python
def test_read_run_includes_tools_actions_and_feedback() -> None:
    store = MessageStore()
    service = RunService(store=store, prototypes_root=Path("prototypes"))  # type: ignore[arg-type]

    read_model = service.read_run("run_123")

    assert read_model["tool_calls"][0]["tool_call_id"] == "tool_call_123"
    assert read_model["service_actions"][0]["service_action_id"] == "service_action_123"
    assert read_model["service_action_decisions"] == []
    assert read_model["feedback_events"][0]["feedback_event_id"] == "feedback_123"
```

- [ ] **Step 2: Run run API tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_run_api.py -v
```

Expected: FAIL because `RunService.read_run()` does not include the new read-model fields.

- [ ] **Step 3: Install runtime adapter in `execute_message`**

Modify imports in `apps/api/services/runs.py`:

```python
from apps.api.services.platform_runtime import PlatformRuntimeAdapter
from platform_sdk import PlatformDeps, platform_context, platform_runtime
```

Modify the prototype invocation block inside `execute_message`:

```python
            entrypoint = load_runtime_entrypoint(self.prototypes_root / run["prototype_name"])
            runtime = PlatformRuntimeAdapter(self.store)
            with platform_context(deps), platform_runtime(runtime):
                result = entrypoint(message, deps)
                if isawaitable(result):
                    result = await result
```

- [ ] **Step 4: Expand `read_run`**

Modify `RunService.read_run()` to include:

```python
            "tool_calls": self.store.tool_calls_for_run(run_id),
            "service_actions": self.store.service_actions_for_run(run_id),
            "service_action_decisions": self.store.service_action_decisions_for_run(run_id),
            "feedback_events": self.store.feedback_events_for_run(run_id),
```

Place these after `model_calls`.

- [ ] **Step 5: Run run API tests**

Run:

```bash
uv run pytest tests/api/test_run_api.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit run integration**

Run:

```bash
git add apps/api/services/runs.py tests/api/test_run_api.py
git commit -m "feat: include tool evidence in run execution"
```

Expected: commit succeeds.

## Task 5: Action Decision, Feedback, And Eval-Candidate API Routes

**Files:**
- Modify: `apps/api/schemas.py`
- Create: `apps/api/services/actions.py`
- Create: `apps/api/services/feedback.py`
- Modify: `apps/api/main.py`
- Test: `tests/api/test_actions_feedback_api.py`

- [ ] **Step 1: Write failing API route tests**

Create `tests/api/test_actions_feedback_api.py`:

```python
from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeActionDecisionService:
    def decide(self, action_id: str, reviewer_actor_id: str, decision: str, reason: str | None):
        assert action_id == "service_action_123"
        assert reviewer_actor_id == "local_reviewer"
        assert decision == "confirm_local_only"
        assert reason == "looks safe"
        return {
            "service_action_id": action_id,
            "service_action_decision_id": "decision_123",
            "status": "confirmed_local_only",
            "decision": decision,
            "audit_event_id": "audit_123",
        }


class FakeFeedbackService:
    def record_feedback(
        self,
        run_id: str,
        actor_id: str,
        message_id: str | None,
        rating: str,
        comment: str | None,
        is_eval_candidate: bool,
    ):
        assert run_id == "run_123"
        assert actor_id == "local_builder"
        assert message_id == "message_123"
        assert rating == "thumbs_up"
        assert comment == "helpful"
        assert is_eval_candidate is False
        return {
            "feedback_event_id": "feedback_123",
            "prototype_run_id": run_id,
            "message_id": message_id,
            "rating": rating,
            "is_eval_candidate": False,
            "audit_event_id": "audit_feedback",
        }

    def mark_eval_candidate(
        self,
        run_id: str,
        actor_id: str,
        message_id: str | None,
        feedback_event_id: str | None,
        reason: str | None,
    ):
        assert run_id == "run_123"
        assert actor_id == "local_builder"
        assert message_id is None
        assert feedback_event_id == "feedback_123"
        assert reason == "great regression case"
        return {
            "feedback_event_id": feedback_event_id,
            "is_eval_candidate": True,
            "audit_event_id": "audit_eval_candidate",
        }


def test_action_decision_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.action_decision_service] = lambda: FakeActionDecisionService()
    try:
        response = TestClient(app).post(
            "/service-actions/service_action_123/decisions",
            json={
                "reviewer_actor_id": "local_reviewer",
                "decision": "confirm_local_only",
                "reason": "looks safe",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed_local_only"
    assert response.json()["audit_event_id"] == "audit_123"


def test_feedback_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.feedback_service] = lambda: FakeFeedbackService()
    try:
        response = TestClient(app).post(
            "/runs/run_123/feedback",
            json={
                "actor_id": "local_builder",
                "message_id": "message_123",
                "rating": "thumbs_up",
                "comment": "helpful",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["feedback_event_id"] == "feedback_123"


def test_eval_candidate_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.feedback_service] = lambda: FakeFeedbackService()
    try:
        response = TestClient(app).post(
            "/runs/run_123/eval-candidates",
            json={
                "actor_id": "local_builder",
                "feedback_event_id": "feedback_123",
                "reason": "great regression case",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["is_eval_candidate"] is True
```

- [ ] **Step 2: Run route tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_actions_feedback_api.py -v
```

Expected: FAIL because route dependencies and service classes do not exist.

- [ ] **Step 3: Add request schemas**

Append to `apps/api/schemas.py`:

```python
class ActionDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_actor_id: str = Field(min_length=1)
    decision: str = Field(pattern="^(confirm_local_only|reject)$")
    reason: str | None = Field(default=None)


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    message_id: str | None = Field(default=None, min_length=1)
    rating: str = Field(pattern="^(thumbs_up|thumbs_down|neutral)$")
    comment: str | None = Field(default=None)
    is_eval_candidate: bool = False


class EvalCandidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    message_id: str | None = Field(default=None, min_length=1)
    feedback_event_id: str | None = Field(default=None, min_length=1)
    reason: str | None = Field(default=None)
```

- [ ] **Step 4: Add action decision service**

Create `apps/api/services/actions.py`:

```python
from __future__ import annotations

from typing import Any

from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class ActionDecisionService:
    def __init__(self, store: SupabasePlatformStore) -> None:
        self.store = store

    def decide(self, action_id: str, reviewer_actor_id: str, decision: str, reason: str | None) -> dict[str, object]:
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
                prototype_namespace=action["prototype_namespace"],
                prototype_run_id=action["prototype_run_id"],
                trace_id=action["trace_id"],
            )
        if not self.store.actor_has_permission(action["prototype_name"], reviewer_actor_id, "review_action"):
            raise PlatformError(
                error_code="AUTH_DENIED",
                message="Reviewer is not allowed to decide proposed actions",
                component="actions",
                retryable=False,
                prototype_namespace=action["prototype_namespace"],
                prototype_run_id=action["prototype_run_id"],
                trace_id=action["trace_id"],
            )
        if action["status"] != "proposed":
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Only proposed actions can be decided",
                component="actions",
                retryable=False,
                prototype_namespace=action["prototype_namespace"],
                prototype_run_id=action["prototype_run_id"],
                trace_id=action["trace_id"],
                details={"status": action["status"]},
            )

        new_status = "confirmed_local_only" if decision == "confirm_local_only" else "rejected"
        self.store.update_service_action_status(action_id, new_status)
        audit_event_id = self.store.insert_audit_event(
            {
                "event_type": "service_action.decided",
                "prototype_name": action["prototype_name"],
                "prototype_namespace": action["prototype_namespace"],
                "prototype_version_id": action["prototype_version_id"],
                "prototype_run_id": action["prototype_run_id"],
                "actor_id": reviewer_actor_id,
                "trace_id": action["trace_id"],
                "environment": action["environment"],
                "status": "succeeded",
                "metadata_snapshot": {
                    "schema_version": "1",
                    "redaction_status": "redacted",
                    "service_action_id": action_id,
                    "decision": decision,
                },
            }
        )
        decision_id = self.store.insert_service_action_decision(
            {
                "service_action_id": action_id,
                "reviewer_actor_id": reviewer_actor_id,
                "decision": decision,
                "reason_redacted": redact_sensitive_text(reason or ""),
                "metadata_snapshot": {"schema_version": "1", "redaction_status": "redacted"},
                "audit_event_id": audit_event_id,
            }
        )
        return {
            "service_action_id": action_id,
            "service_action_decision_id": decision_id,
            "status": new_status,
            "decision": decision,
            "audit_event_id": audit_event_id,
        }
```

- [ ] **Step 5: Add feedback service**

Create `apps/api/services/feedback.py`:

```python
from __future__ import annotations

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
        self._ensure_feedback_actor(run, actor_id)
        if message_id and not self.store.message_belongs_to_run(run_id, message_id):
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Feedback message does not belong to run",
                component="feedback",
                retryable=False,
                prototype_namespace=run["prototype_namespace"],
                prototype_run_id=run_id,
                trace_id=run["trace_id"],
            )
        feedback_event_id = self.store.insert_feedback_event(
            {
                "prototype_run_id": run_id,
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
                "metadata_snapshot": {"schema_version": "1", "redaction_status": "redacted", "source": "api"},
            }
        )
        audit_event_id = self._audit(run, actor_id, "feedback.recorded", {"feedback_event_id": feedback_event_id})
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
            if feedback is None or feedback["prototype_run_id"] != run_id:
                raise PlatformError(
                    error_code="NOT_FOUND",
                    message="Feedback event was not found for run",
                    component="feedback",
                    retryable=False,
                    details={"feedback_event_id": feedback_event_id, "prototype_run_id": run_id},
                )
            run = self._run(run_id)
            self._ensure_feedback_actor(run, actor_id)
            metadata = {
                "schema_version": "1",
                "redaction_status": "redacted",
                "eval_candidate_reason": redact_sensitive_text(reason or ""),
            }
            self.store.mark_feedback_eval_candidate(feedback_event_id, metadata)
            audit_event_id = self._audit(run, actor_id, "feedback.eval_candidate_marked", {"feedback_event_id": feedback_event_id})
            return {"feedback_event_id": feedback_event_id, "is_eval_candidate": True, "audit_event_id": audit_event_id}

        created = self.record_feedback(
            run_id=run_id,
            actor_id=actor_id,
            message_id=message_id,
            rating="neutral",
            comment=reason,
            is_eval_candidate=True,
        )
        return {
            "feedback_event_id": created["feedback_event_id"],
            "is_eval_candidate": True,
            "audit_event_id": created["audit_event_id"],
        }

    def _run(self, run_id: str) -> dict[str, object]:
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

    def _ensure_feedback_actor(self, run: dict[str, object], actor_id: str) -> None:
        if actor_id == run["actor_id"]:
            return
        if self.store.actor_has_permission(str(run["prototype_name"]), actor_id, "review_action"):
            return
        raise PlatformError(
            error_code="AUTH_DENIED",
            message="Actor is not allowed to record feedback for this run",
            component="feedback",
            retryable=False,
            prototype_namespace=str(run["prototype_namespace"]),
            prototype_run_id=str(run["prototype_run_id"]),
            trace_id=str(run["trace_id"]),
        )

    def _audit(self, run: dict[str, object], actor_id: str, event_type: str, metadata: dict[str, object]) -> str:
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
                "metadata_snapshot": {"schema_version": "1", "redaction_status": "redacted", **metadata},
            }
        )
```

- [ ] **Step 6: Add FastAPI dependencies and routes**

Modify imports in `apps/api/main.py`:

```python
from apps.api.schemas import (
    ActionDecisionRequest,
    CreateRunRequest,
    EvalCandidateRequest,
    ExecuteMessageRequest,
    FeedbackRequest,
)
from apps.api.services.actions import ActionDecisionService
from apps.api.services.feedback import FeedbackService
```

Add dependencies:

```python
def action_decision_service(store: SupabasePlatformStore = Depends(platform_store)) -> ActionDecisionService:
    return ActionDecisionService(store=store)


def feedback_service(store: SupabasePlatformStore = Depends(platform_store)) -> FeedbackService:
    return FeedbackService(store=store)
```

Add routes before `/metrics`:

```python
@app.post("/service-actions/{action_id}/decisions")
def decide_service_action(
    action_id: str,
    request: ActionDecisionRequest,
    service: ActionDecisionService = Depends(action_decision_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/service-actions/decisions").inc()
    try:
        return service.decide(
            action_id=action_id,
            reviewer_actor_id=request.reviewer_actor_id,
            decision=request.decision,
            reason=request.reason,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs/{run_id}/feedback")
def record_run_feedback(
    run_id: str,
    request: FeedbackRequest,
    service: FeedbackService = Depends(feedback_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/feedback").inc()
    try:
        return service.record_feedback(
            run_id=run_id,
            actor_id=request.actor_id,
            message_id=request.message_id,
            rating=request.rating,
            comment=request.comment,
            is_eval_candidate=request.is_eval_candidate,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs/{run_id}/eval-candidates")
def mark_eval_candidate(
    run_id: str,
    request: EvalCandidateRequest,
    service: FeedbackService = Depends(feedback_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/eval-candidates").inc()
    try:
        return service.mark_eval_candidate(
            run_id=run_id,
            actor_id=request.actor_id,
            message_id=request.message_id,
            feedback_event_id=request.feedback_event_id,
            reason=request.reason,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)
```

- [ ] **Step 7: Run action and feedback API tests**

Run:

```bash
uv run pytest tests/api/test_actions_feedback_api.py -v
```

Expected: PASS.

- [ ] **Step 8: Commit action and feedback routes**

Run:

```bash
git add apps/api/schemas.py apps/api/main.py apps/api/services/actions.py apps/api/services/feedback.py tests/api/test_actions_feedback_api.py
git commit -m "feat: add action decisions and feedback routes"
```

Expected: commit succeeds.

## Task 6: Starter Prototype Tools And Manifest Declarations

**Files:**
- Modify: `prototypes/support_agent/prototype.py`
- Modify: `prototypes/support_agent/prototype.yaml`
- Modify: `tests/api/test_manifest.py`

- [ ] **Step 1: Update manifest test fixture for Slack**

Modify `VALID_MANIFEST` in `tests/api/test_manifest.py` so the `tools` section contains:

```yaml
tools:
  - name: support-kb.search
    kind: database
    mode: read
  - name: jira.create_ticket
    kind: service
    mode: proposed_write
  - name: slack.notify
    kind: service
    mode: local_custom_event
```

Modify `FakeLookup.__init__` so connectors include Slack:

```python
        self.connectors = {"support-kb", "jira", "slack"}
```

Modify `_manifest()` in `tests/api/test_registration_api.py` so it includes Slack with `mode: local_custom_event`.

- [ ] **Step 2: Run manifest tests**

Run:

```bash
uv run pytest tests/api/test_manifest.py tests/api/test_registration_api.py -v
```

Expected: PASS after fixture-only updates.

- [ ] **Step 3: Update starter manifest**

Modify `prototypes/support_agent/prototype.yaml`:

```yaml
name: support_agent
namespace: support.local.support_agent
display_name: Support Agent
owner: local_builder
environment: dev
model_alias: support.fast
risk_level: low
data_classification: sample
auth_required: true
tools:
  - name: support-kb.search
    kind: database
    mode: read
  - name: jira.create_ticket
    kind: service
    mode: proposed_write
  - name: slack.notify
    kind: service
    mode: local_custom_event
evaluation:
  pack: support_agent_default
  minimum_cases: 5
  latency_threshold_ms: 8000
dashboard:
  baseline_manual_minutes: 10
promotion:
  target: local_only
  notes: "Not approved for UAT or production."
```

- [ ] **Step 4: Update starter prototype**

Replace `prototypes/support_agent/prototype.py` with:

```python
from __future__ import annotations

from pydantic_ai import Agent, RunContext

from platform_sdk import PlatformDeps, get_database, get_service, platform_model, requires_auth


@requires_auth
async def run_chat(message: str, deps: PlatformDeps) -> str:
    agent = Agent(
        platform_model("support.fast"),
        deps_type=PlatformDeps,
        instructions=(
            "You are a concise support agent. Use the knowledge base for policy questions. "
            "When the user asks to open or track a support issue, propose a Jira ticket instead "
            "of claiming an external ticket was created. Keep the final answer action oriented."
        ),
    )

    @agent.tool
    async def search_knowledge_base(ctx: RunContext[PlatformDeps], query: str) -> list[dict[str, object]]:
        async with get_database("support-kb", ctx=ctx) as db:
            return await db.vector_search(query, limit=5)

    @agent.tool
    @requires_auth
    async def create_ticket(ctx: RunContext[PlatformDeps], issue: str, priority: str) -> dict[str, object]:
        async with get_service("jira", ctx=ctx) as jira:
            return await jira.create_issue(issue=issue, priority=priority)

    @agent.tool
    async def notify_support_channel(ctx: RunContext[PlatformDeps], message: str) -> dict[str, object]:
        async with get_service("slack", ctx=ctx) as slack:
            return await slack.notify(channel="#local-support", message=message)

    result = await agent.run(message, deps=deps)
    return str(result.output)
```

- [ ] **Step 5: Run prototype loader and manifest tests**

Run:

```bash
uv run pytest tests/api/test_manifest.py tests/api/test_prototype_loader.py tests/api/test_registration_api.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit starter prototype updates**

Run:

```bash
git add prototypes/support_agent/prototype.py prototypes/support_agent/prototype.yaml tests/api/test_manifest.py tests/api/test_registration_api.py
git commit -m "feat: add support agent managed tools"
```

Expected: commit succeeds.

## Task 7: Streamlit Chat Playground

**Files:**
- Modify: `apps/testbench/app.py`
- Create: `tests/testbench/test_chat_playground_contract.py`

- [ ] **Step 1: Write failing testbench source contract test**

Create `tests/testbench/test_chat_playground_contract.py`:

```python
from __future__ import annotations

from pathlib import Path


def test_testbench_contains_chat_playground_controls() -> None:
    source = Path("apps/testbench/app.py").read_text()

    assert "Agentic Platform Chat Playground" in source
    assert "st.chat_input" in source
    assert "/prototypes" in source
    assert "/runs" in source
    assert "/feedback" in source
    assert "/eval-candidates" in source
    assert "/service-actions/" in source
```

- [ ] **Step 2: Run testbench test to verify it fails**

Run:

```bash
uv run pytest tests/testbench/test_chat_playground_contract.py -v
```

Expected: FAIL because the current testbench only renders API health.

- [ ] **Step 3: Replace testbench with chat playground**

Replace `apps/testbench/app.py` with:

```python
from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st


API_URL = os.getenv("PLATFORM_API_URL", "http://api:8000")
LOCAL_USERS = ["local_builder", "local_reviewer", "local_readonly"]


def _api_get(path: str) -> dict[str, Any]:
    response = httpx.get(f"{API_URL}{path}", timeout=10.0)
    response.raise_for_status()
    return response.json()


def _api_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = httpx.post(f"{API_URL}{path}", json=payload, timeout=60.0)
    response.raise_for_status()
    return response.json()


def _ensure_state() -> None:
    st.session_state.setdefault("run_id", None)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("last_run", None)


def _load_prototypes() -> list[dict[str, Any]]:
    try:
        return list(_api_get("/prototypes").get("prototypes", []))
    except Exception as exc:
        st.error(f"Could not load prototypes: {exc}")
        return []


def _create_run(prototype_name: str, actor_id: str) -> dict[str, Any]:
    run = _api_post("/runs", {"prototype_name": prototype_name, "actor_id": actor_id})
    st.session_state.run_id = run["prototype_run_id"]
    return run


def _send_message(message: str, prototype_name: str, actor_id: str) -> None:
    if not st.session_state.run_id:
        _create_run(prototype_name, actor_id)
    response = _api_post(f"/runs/{st.session_state.run_id}/messages", {"message": message})
    st.session_state.messages.append({"role": "user", "content": message})
    st.session_state.messages.append({"role": "assistant", "content": response.get("assistant_message", "")})
    st.session_state.last_run = _api_get(f"/runs/{st.session_state.run_id}")


def _render_evidence(run: dict[str, Any] | None, actor_id: str) -> None:
    if not run:
        st.info("Run evidence appears after the first message.")
        return

    st.caption(f"Run `{run['prototype_run_id']}` | Trace `{run['trace_id']}` | Status `{run['status']}`")
    if run.get("error_code"):
        st.error(f"Structured error: {run['error_code']}")

    with st.expander("Tool Calls", expanded=False):
        st.json(run.get("tool_calls", []))

    with st.expander("Proposed Actions", expanded=True):
        actions = run.get("service_actions", [])
        if not actions:
            st.write("No proposed actions yet.")
        for action in actions:
            st.json(action)
            if action.get("status") == "proposed":
                reason = st.text_input("Decision reason", key=f"reason_{action['service_action_id']}")
                col_confirm, col_reject = st.columns(2)
                with col_confirm:
                    if st.button("Confirm local only", key=f"confirm_{action['service_action_id']}"):
                        _api_post(
                            f"/service-actions/{action['service_action_id']}/decisions",
                            {
                                "reviewer_actor_id": actor_id,
                                "decision": "confirm_local_only",
                                "reason": reason,
                            },
                        )
                        st.session_state.last_run = _api_get(f"/runs/{run['prototype_run_id']}")
                        st.rerun()
                with col_reject:
                    if st.button("Reject", key=f"reject_{action['service_action_id']}"):
                        _api_post(
                            f"/service-actions/{action['service_action_id']}/decisions",
                            {
                                "reviewer_actor_id": actor_id,
                                "decision": "reject",
                                "reason": reason,
                            },
                        )
                        st.session_state.last_run = _api_get(f"/runs/{run['prototype_run_id']}")
                        st.rerun()

    with st.expander("Feedback", expanded=True):
        rating = st.radio("Rating", ["thumbs_up", "thumbs_down", "neutral"], horizontal=True)
        comment = st.text_area("Feedback comment")
        if st.button("Record feedback"):
            _api_post(
                f"/runs/{run['prototype_run_id']}/feedback",
                {
                    "actor_id": actor_id,
                    "message_id": None,
                    "rating": rating,
                    "comment": comment,
                    "is_eval_candidate": False,
                },
            )
            st.session_state.last_run = _api_get(f"/runs/{run['prototype_run_id']}")
            st.rerun()
        if st.button("Mark eval candidate"):
            _api_post(
                f"/runs/{run['prototype_run_id']}/eval-candidates",
                {"actor_id": actor_id, "reason": comment},
            )
            st.session_state.last_run = _api_get(f"/runs/{run['prototype_run_id']}")
            st.rerun()

    with st.expander("Feedback Events", expanded=False):
        st.json(run.get("feedback_events", []))


st.set_page_config(page_title="Agentic Platform Chat Playground", layout="wide")
_ensure_state()

st.title("Agentic Platform Chat Playground")

try:
    health = _api_get("/health")
    st.caption(f"Platform API: {health.get('status', 'unknown')}")
except Exception as exc:
    st.error(f"Platform API unavailable: {exc}")
    st.stop()

prototypes = _load_prototypes()
if not prototypes:
    st.warning("No registered prototypes found. Register `support_agent` first.")
    st.stop()

left, right = st.columns([2, 1])

with right:
    prototype_names = [prototype["name"] for prototype in prototypes]
    selected_prototype = st.selectbox("Prototype", prototype_names)
    selected_actor = st.selectbox("Local user", LOCAL_USERS)
    if st.button("Start new run"):
        st.session_state.run_id = None
        st.session_state.messages = []
        st.session_state.last_run = None
        _create_run(selected_prototype, selected_actor)
        st.rerun()
    _render_evidence(st.session_state.last_run, selected_actor)

with left:
    st.subheader(selected_prototype)
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    prompt = st.chat_input("Send input to the workflow")
    if prompt:
        with st.spinner("Running workflow..."):
            try:
                _send_message(prompt, selected_prototype, selected_actor)
                st.rerun()
            except httpx.HTTPStatusError as exc:
                st.error(exc.response.text)
            except Exception as exc:
                st.error(f"Workflow request failed: {exc}")
```

- [ ] **Step 4: Run testbench contract test**

Run:

```bash
uv run pytest tests/testbench/test_chat_playground_contract.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit chat playground**

Run:

```bash
git add apps/testbench/app.py tests/testbench/test_chat_playground_contract.py
git commit -m "feat: add testbench chat playground"
```

Expected: commit succeeds.

## Task 8: Final Fast Verification And Live Supabase Notes

**Files:**
- No new files.

- [ ] **Step 1: Run fast SDK/API/testbench suite**

Run:

```bash
uv run pytest tests/sdk tests/api tests/testbench tests/config tests/cli -v
```

Expected: PASS.

- [ ] **Step 2: Run integration tests when local Supabase is available**

Run:

```bash
SUPABASE_URL=http://127.0.0.1:54321 SUPABASE_SERVICE_ROLE_KEY=<local-service-role-key> uv run pytest tests/integration -m supabase_live -v
```

Expected when Supabase is running and migrations are applied: PASS. If Supabase is not running, record that live verification was not run and include the command above in the handoff.

- [ ] **Step 3: Inspect git status**

Run:

```bash
git status --short
```

Expected: only pre-existing unrelated migration/archive changes remain, or a clean tree if those are gone. No uncommitted Milestone 3 files should remain.

- [ ] **Step 4: Final handoff**

Report:

- Fast verification command and result.
- Whether live Supabase verification ran.
- Commits created for the milestone.
- Any remaining local-only caveats, especially that Jira and Slack still perform no external writes.
