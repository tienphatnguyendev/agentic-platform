# SDK Prototype Runs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Milestone 2 so `support_agent` can be registered, versioned, invoked, and read through the Platform API with live local Supabase as the registration and run source of truth.

**Architecture:** Add a Supabase-backed repository under `apps/api/storage`, platform services under `apps/api/services`, thin FastAPI routes in `apps/api/main.py`, prototype CLI commands in `apps/cli`, and SDK runtime helpers in `platform_sdk`. Fast tests cover pure validation and SDK behavior; live Supabase tests verify the accepted registration and run APIs against the local stack.

**Tech Stack:** Python 3.11, FastAPI, Pydantic v2, Pydantic AI 0.8.1, Supabase Python client, Postgres migrations through Supabase CLI, argparse, pytest, PyYAML, LiteLLM proxy through OpenAI-compatible Pydantic AI provider.

---

## Scope Check

The approved spec covers one subsystem: the Milestone 2 runtime spine. Tool execution, feedback, evaluation, dashboards, proposed actions, and handoff bundles are outside this plan. Those items must not be implemented while executing this plan.

## File Structure

Create or modify these files only:

- `services/supabase/supabase/migrations/0002_sdk_prototype_runs.sql` - adds versioned registry, route, run, message, model-call, session, and audit schema.
- `services/supabase/supabase/seed.sql` - preserves deterministic identities, aliases, permissions, connectors, and starter cases.
- `.env.example` - documents the local prototype virtual-key env reference used by Milestone 2.
- `platform_sdk/errors.py` - structured platform error classes and JSON serialization.
- `platform_sdk/context.py` - `PlatformDeps`, contextvar helpers, and dry-run flag detection.
- `platform_sdk/models.py` - `platform_model` implementation using Pydantic AI `TestModel` during registration dry run and `OpenAIModel` plus `OpenAIProvider` during runtime.
- `platform_sdk/__init__.py` - exports Milestone 2 SDK surface.
- `apps/api/schemas.py` - Pydantic request and response models for prototype and run APIs.
- `apps/api/manifest.py` - manifest loading and validation against live Supabase seed data.
- `apps/api/fingerprints.py` - deterministic prototype version fingerprinting.
- `apps/api/prototype_loader.py` - dry-run import and runtime entrypoint import helpers.
- `apps/api/storage/__init__.py` - storage package marker.
- `apps/api/storage/supabase_store.py` - Supabase repository for registry, runs, messages, model calls, and audits.
- `apps/api/services/__init__.py` - services package marker.
- `apps/api/services/registration.py` - idempotent registration service.
- `apps/api/services/runs.py` - run creation, message execution, and read-model service.
- `apps/api/main.py` - adds dependencies and Milestone 2 routes while keeping existing health/config routes.
- `apps/cli/prototype.py` - `platform prototype list/register` command handlers.
- `apps/cli/main.py` - parser and dispatch for prototype commands.
- `prototypes/support_agent/prototype.py` - starter prototype entrypoint using `platform_sdk`.
- `tests/sdk/test_errors.py` - structured error serialization tests.
- `tests/sdk/test_platform_model.py` - SDK dry-run and runtime model configuration tests.
- `tests/api/test_manifest.py` - manifest validation tests with a fake metadata lookup.
- `tests/api/test_fingerprints.py` - fingerprint stability tests.
- `tests/api/test_prototype_loader.py` - dry-run import guard tests.
- `tests/api/test_registration_api.py` - FastAPI route tests with fake services.
- `tests/api/test_run_api.py` - FastAPI route tests with fake services.
- `tests/cli/test_main.py` - parser and dispatch tests for prototype commands.
- `tests/cli/test_prototype.py` - CLI output tests using fake services.
- `tests/integration/test_sdk_prototype_runs_supabase.py` - live local Supabase registration and run API tests.
- `pyproject.toml` - pytest marker configuration for live Supabase tests.

## Task 1: Supabase Schema For SDK Prototype Runs

**Files:**
- Create: `services/supabase/supabase/migrations/0002_sdk_prototype_runs.sql`
- Modify: `services/supabase/supabase/seed.sql`
- Modify: `.env.example`
- Modify: `pyproject.toml`
- Test: `tests/integration/test_sdk_prototype_runs_supabase.py`

- [ ] **Step 1: Write the failing live schema test**

Create `tests/integration/test_sdk_prototype_runs_supabase.py` with this initial content:

```python
from __future__ import annotations

import os

import pytest
from supabase import Client, create_client


pytestmark = pytest.mark.supabase_live


def _supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for live Supabase tests")
    return create_client(url, key)


def test_sdk_run_schema_tables_exist() -> None:
    client = _supabase()

    for table in (
        "prototype_versions",
        "prototype_model_routes",
        "prototype_tools",
        "local_sessions",
        "prototype_runs",
        "chat_messages",
        "model_calls",
        "audit_events",
    ):
        response = client.table(table).select("*").limit(1).execute()
        assert response.data == [] or isinstance(response.data, list)


def test_seed_records_required_by_registration_exist() -> None:
    client = _supabase()

    aliases = client.table("model_aliases").select("alias,enabled").eq("alias", "support.fast").execute()
    identities = client.table("local_identities").select("actor_id").eq("actor_id", "local_builder").execute()
    permissions = (
        client.table("prototype_permissions")
        .select("prototype_name,actor_id,permission")
        .eq("prototype_name", "support_agent")
        .eq("actor_id", "local_builder")
        .eq("permission", "chat")
        .execute()
    )

    assert aliases.data == [{"alias": "support.fast", "enabled": True}]
    assert identities.data == [{"actor_id": "local_builder"}]
    assert permissions.data == [
        {"prototype_name": "support_agent", "actor_id": "local_builder", "permission": "chat"}
    ]
```

- [ ] **Step 2: Run the live schema test and verify it fails before migration**

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected: FAIL when live Supabase is available because one or more Milestone 2 tables do not exist. If Supabase env vars are missing, the test reports SKIPPED and the worker must start the local stack before using this as acceptance evidence.

- [ ] **Step 3: Add the migration**

Create `services/supabase/supabase/migrations/0002_sdk_prototype_runs.sql` with:

```sql
alter table prototypes
  add column if not exists enabled boolean not null default true,
  add column if not exists environment text not null default 'dev',
  add column if not exists data_classification text not null default 'sample',
  add column if not exists auth_required boolean not null default true,
  add column if not exists active_version_id text;

create table if not exists prototype_versions (
  prototype_version_id text primary key,
  prototype_name text not null references prototypes(name),
  namespace text not null,
  fingerprint text not null,
  manifest_snapshot jsonb not null,
  source_snapshot jsonb not null,
  status text not null check (status in ('active', 'inactive', 'registration_failed')),
  created_at timestamptz not null default now(),
  registered_at timestamptz not null default now(),
  unique (prototype_name, fingerprint)
);

create table if not exists prototype_model_routes (
  route_id text primary key,
  prototype_name text not null references prototypes(name),
  prototype_version_id text not null references prototype_versions(prototype_version_id),
  model_alias text not null references model_aliases(alias),
  litellm_virtual_key_ref text not null,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists prototype_tools (
  prototype_tool_id text primary key,
  prototype_name text not null references prototypes(name),
  prototype_version_id text not null references prototype_versions(prototype_version_id),
  tool_name text not null,
  tool_kind text not null check (tool_kind in ('database', 'service', 'event')),
  tool_mode text not null check (tool_mode in ('read', 'proposed_write', 'local_custom_event')),
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  created_at timestamptz not null default now(),
  unique (prototype_version_id, tool_name)
);

create table if not exists local_sessions (
  session_id text primary key,
  actor_id text not null references local_identities(actor_id),
  environment text not null default 'dev',
  created_at timestamptz not null default now(),
  expires_at timestamptz
);

create table if not exists prototype_runs (
  prototype_run_id text primary key,
  trace_id text not null,
  prototype_name text not null references prototypes(name),
  prototype_namespace text not null,
  prototype_version_id text not null references prototype_versions(prototype_version_id),
  actor_id text not null references local_identities(actor_id),
  session_id text not null references local_sessions(session_id),
  environment text not null default 'dev',
  model_alias text not null references model_aliases(alias),
  route_id text not null references prototype_model_routes(route_id),
  status text not null check (status in ('created', 'running', 'succeeded', 'failed', 'cancelled')),
  error_code text,
  mlflow_run_id text,
  mlflow_trace_id text,
  started_at timestamptz not null default now(),
  completed_at timestamptz
);

create table if not exists chat_messages (
  message_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  role text not null check (role in ('user', 'assistant', 'system', 'tool')),
  content_redacted text not null,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  status text not null check (status in ('created', 'succeeded', 'failed')),
  error_code text,
  created_at timestamptz not null default now()
);

create table if not exists model_calls (
  model_call_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_version_id text not null references prototype_versions(prototype_version_id),
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  model_alias text not null references model_aliases(alias),
  route_id text not null references prototype_model_routes(route_id),
  litellm_virtual_key_ref text not null,
  litellm_request_id text,
  status text not null check (status in ('attempted', 'succeeded', 'failed', 'denied')),
  error_code text,
  request_metadata jsonb not null default '{}'::jsonb,
  response_metadata jsonb not null default '{}'::jsonb,
  started_at timestamptz not null default now(),
  completed_at timestamptz
);

create table if not exists audit_events (
  audit_event_id text primary key,
  event_type text not null,
  prototype_name text,
  prototype_namespace text,
  prototype_version_id text,
  prototype_run_id text,
  actor_id text,
  trace_id text,
  environment text not null default 'dev',
  status text not null check (status in ('attempted', 'succeeded', 'failed', 'denied')),
  error_code text,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_prototype_versions_name_status
  on prototype_versions (prototype_name, status);

create index if not exists idx_prototype_model_routes_version
  on prototype_model_routes (prototype_version_id, enabled);

create index if not exists idx_prototype_runs_version
  on prototype_runs (prototype_version_id, started_at desc);

create index if not exists idx_chat_messages_run
  on chat_messages (prototype_run_id, created_at);

create index if not exists idx_model_calls_run
  on model_calls (prototype_run_id, started_at);

create index if not exists idx_audit_events_run
  on audit_events (prototype_run_id, created_at);
```

- [ ] **Step 4: Update local env documentation for prototype virtual keys**

Add these lines to `.env.example` under the LiteLLM gateway section:

```dotenv
# Prototype-scoped LiteLLM virtual keys. Values are local-only and may be seeded manually in LiteLLM.
PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT=
```

- [ ] **Step 5: Register the live Supabase pytest marker**

Add this marker entry under `[tool.pytest.ini_options]` in `pyproject.toml`:

```toml
markers = [
  "supabase_live: requires the local Supabase stack and service role key",
]
```

- [ ] **Step 6: Run migration and seed against local Supabase**

Run:

```bash
supabase --workdir services/supabase db reset
```

Expected: Supabase applies `0001_bootstrap_local_platform.sql`, applies `0002_sdk_prototype_runs.sql`, and loads `seed.sql` without SQL errors.

- [ ] **Step 7: Run the live schema test and verify it passes**

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected: 2 passed when live Supabase env vars are set.

- [ ] **Step 8: Commit**

Run:

```bash
git add services/supabase/supabase/migrations/0002_sdk_prototype_runs.sql services/supabase/supabase/seed.sql .env.example pyproject.toml tests/integration/test_sdk_prototype_runs_supabase.py
git commit -m "feat: add sdk run supabase schema"
```

## Task 2: SDK Errors, Context, And LiteLLM Model Factory

**Files:**
- Create: `platform_sdk/errors.py`
- Create: `platform_sdk/context.py`
- Create: `platform_sdk/models.py`
- Modify: `platform_sdk/__init__.py`
- Test: `tests/sdk/test_errors.py`
- Test: `tests/sdk/test_platform_model.py`

- [ ] **Step 1: Write failing structured error tests**

Create `tests/sdk/test_errors.py` with:

```python
from platform_sdk.errors import PlatformError


def test_platform_error_serializes_redacted_details() -> None:
    error = PlatformError(
        error_code="CONFIGURATION_ERROR",
        message="Missing model route",
        component="platform_sdk",
        retryable=False,
        prototype_namespace="support.local.support_agent",
        prototype_run_id="run_123",
        trace_id="trace_123",
        audit_event_id="audit_123",
        details={"secret": "sk-live-secret", "field": "model_alias"},
    )

    body = error.to_dict()

    assert body == {
        "error": {
            "error_code": "CONFIGURATION_ERROR",
            "message": "Missing model route",
            "component": "platform_sdk",
            "retryable": False,
            "prototype_namespace": "support.local.support_agent",
            "prototype_run_id": "run_123",
            "trace_id": "trace_123",
            "audit_event_id": "audit_123",
            "details": {"secret": "[REDACTED]", "field": "model_alias"},
        }
    }
```

- [ ] **Step 2: Write failing SDK model tests**

Create `tests/sdk/test_platform_model.py` with:

```python
from __future__ import annotations

import pytest
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.models.test import TestModel

from platform_sdk import PlatformDeps, platform_context, platform_model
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


def test_platform_model_returns_test_model_during_registration_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_REGISTRATION_DRY_RUN", "1")

    model = platform_model("support.fast")

    assert isinstance(model, TestModel)


def test_platform_model_requires_proxy_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.delenv("LITELLM_PROXY_URL", raising=False)
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        with pytest.raises(PlatformError) as exc:
            platform_model("support.fast")

    assert exc.value.error_code == "CONFIGURATION_ERROR"


def test_platform_model_rejects_alias_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        with pytest.raises(PlatformError) as exc:
            platform_model("analysis.strong")

    assert exc.value.error_code == "POLICY_DENIED"


def test_platform_model_builds_openai_model_for_litellm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        model = platform_model("support.fast")

    assert isinstance(model, OpenAIModel)
```

- [ ] **Step 3: Run SDK tests and verify they fail**

Run:

```bash
uv run pytest tests/sdk/test_errors.py tests/sdk/test_platform_model.py -v
```

Expected: FAIL because the SDK modules do not exist.

- [ ] **Step 4: Implement structured errors**

Create `platform_sdk/errors.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


SECRET_KEYS = ("secret", "key", "token", "password", "credential")


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if any(token in key.lower() for token in SECRET_KEYS) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


@dataclass
class PlatformError(Exception):
    error_code: str
    message: str
    component: str
    retryable: bool = False
    prototype_namespace: str | None = None
    prototype_run_id: str | None = None
    trace_id: str | None = None
    audit_event_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "error_code": self.error_code,
                "message": self.message,
                "component": self.component,
                "retryable": self.retryable,
                "prototype_namespace": self.prototype_namespace,
                "prototype_run_id": self.prototype_run_id,
                "trace_id": self.trace_id,
                "audit_event_id": self.audit_event_id,
                "details": _redact(self.details),
            }
        }
```

- [ ] **Step 5: Implement runtime context**

Create `platform_sdk/context.py` with:

```python
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import os
from typing import Iterator

from pydantic import BaseModel, ConfigDict


class PlatformDeps(BaseModel):
    model_config = ConfigDict(frozen=True)

    prototype_run_id: str
    trace_id: str
    prototype_namespace: str
    prototype_version_id: str
    environment: str
    actor_id: str
    session_id: str
    model_alias: str
    permission_snapshot_id: str
    litellm_virtual_key_ref: str
    mlflow_run_id: str | None = None
    mlflow_trace_id: str | None = None
    request_timeout_ms: int | None = None
    redaction_policy_snapshot: dict[str, str] | None = None


_current_deps: ContextVar[PlatformDeps | None] = ContextVar("platform_deps", default=None)


def current_deps() -> PlatformDeps | None:
    return _current_deps.get()


@contextmanager
def platform_context(deps: PlatformDeps) -> Iterator[PlatformDeps]:
    token = _current_deps.set(deps)
    try:
        yield deps
    finally:
        _current_deps.reset(token)


def registration_dry_run_enabled() -> bool:
    return os.getenv("PLATFORM_REGISTRATION_DRY_RUN") == "1"
```

- [ ] **Step 6: Implement `platform_model`**

Create `platform_sdk/models.py` with:

```python
from __future__ import annotations

import os

from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.openai import OpenAIProvider

from platform_sdk.context import PlatformDeps, current_deps, registration_dry_run_enabled
from platform_sdk.errors import PlatformError


def _proxy_base_url() -> str:
    raw = os.getenv("LITELLM_PROXY_URL")
    if not raw:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="LITELLM_PROXY_URL is required for platform_model",
            component="platform_sdk",
            retryable=True,
        )
    return f"{raw.rstrip('/')}/v1"


def _env_name_from_ref(ref: str) -> str:
    prefix = "env:"
    if not ref.startswith(prefix):
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="LiteLLM virtual-key reference must use env:NAME syntax in local mode",
            component="platform_sdk",
            retryable=False,
            details={"litellm_virtual_key_ref": ref},
        )
    return ref[len(prefix) :]


def _virtual_key(deps: PlatformDeps) -> str:
    env_name = _env_name_from_ref(deps.litellm_virtual_key_ref)
    value = os.getenv(env_name)
    if not value:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message=f"{env_name} is required for the prototype LiteLLM route",
            component="platform_sdk",
            retryable=True,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            details={"litellm_virtual_key_ref": deps.litellm_virtual_key_ref},
        )
    return value


def platform_model(alias: str):
    if registration_dry_run_enabled():
        return TestModel(custom_output_text="registration dry run")

    deps = current_deps()
    if deps is None:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="PlatformDeps context is required for platform_model",
            component="platform_sdk",
            retryable=False,
            details={"model_alias": alias},
        )
    if alias != deps.model_alias:
        raise PlatformError(
            error_code="POLICY_DENIED",
            message="Requested model alias is not allowed for this prototype run",
            component="platform_sdk",
            retryable=False,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            details={"requested_alias": alias, "allowed_alias": deps.model_alias},
        )

    provider = OpenAIProvider(base_url=_proxy_base_url(), api_key=_virtual_key(deps))
    return OpenAIModel(alias, provider=provider)
```

- [ ] **Step 7: Export SDK surface**

Replace `platform_sdk/__init__.py` with:

```python
from platform_sdk.context import PlatformDeps, current_deps, platform_context, registration_dry_run_enabled
from platform_sdk.errors import PlatformError
from platform_sdk.models import platform_model

__all__ = [
    "PlatformDeps",
    "PlatformError",
    "current_deps",
    "platform_context",
    "platform_model",
    "registration_dry_run_enabled",
]
```

- [ ] **Step 8: Run SDK tests and verify they pass**

Run:

```bash
uv run pytest tests/sdk/test_errors.py tests/sdk/test_platform_model.py -v
```

Expected: all SDK tests pass.

- [ ] **Step 9: Commit**

Run:

```bash
git add platform_sdk/errors.py platform_sdk/context.py platform_sdk/models.py platform_sdk/__init__.py tests/sdk/test_errors.py tests/sdk/test_platform_model.py
git commit -m "feat: add platform sdk model context"
```

## Task 3: Manifest Validation And Fingerprinting

**Files:**
- Create: `apps/api/manifest.py`
- Create: `apps/api/fingerprints.py`
- Test: `tests/api/test_manifest.py`
- Test: `tests/api/test_fingerprints.py`

- [ ] **Step 1: Write failing manifest validation tests**

Create `tests/api/test_manifest.py` with:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from apps.api.manifest import ManifestLookup, load_and_validate_manifest
from platform_sdk.errors import PlatformError


class FakeLookup:
    def __init__(self) -> None:
        self.identities = {"local_builder"}
        self.aliases = {"support.fast"}
        self.connectors = {"support-kb", "jira"}

    def owner_exists(self, actor_id: str) -> bool:
        return actor_id in self.identities

    def model_alias_enabled(self, alias: str) -> bool:
        return alias in self.aliases

    def connector_enabled(self, connector_name: str) -> bool:
        return connector_name in self.connectors


def _write_manifest(tmp_path: Path, body: str) -> Path:
    root = tmp_path / "support_agent"
    root.mkdir()
    (root / "prototype.yaml").write_text(body)
    return root


VALID_MANIFEST = """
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
evaluation:
  pack: support_agent_default
  minimum_cases: 5
  latency_threshold_ms: 8000
dashboard:
  baseline_manual_minutes: 10
promotion:
  target: local_only
  notes: Not approved for UAT or production.
"""


def test_load_and_validate_manifest_accepts_support_agent(tmp_path: Path) -> None:
    root = _write_manifest(tmp_path, VALID_MANIFEST)

    manifest = load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert manifest.name == "support_agent"
    assert manifest.namespace == "support.local.support_agent"
    assert manifest.tools[0].connector_name == "support-kb"
    assert manifest.tools[0].connector_action == "search"


@pytest.mark.parametrize(
    ("replacement", "error_fragment"),
    [
        ("namespace: support", "namespace"),
        ("environment: prod", "environment"),
        ("risk_level: critical", "risk_level"),
        ("model_alias: missing.alias", "model_alias"),
        ("owner: missing_owner", "owner"),
        ("mode: write", "mode"),
    ],
)
def test_manifest_validation_rejects_invalid_governance_fields(
    tmp_path: Path,
    replacement: str,
    error_fragment: str,
) -> None:
    text = VALID_MANIFEST
    for line in VALID_MANIFEST.splitlines():
        if replacement.split(":", 1)[0] == line.split(":", 1)[0]:
            text = text.replace(line, replacement)
            break
    root = _write_manifest(tmp_path, text)

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert error_fragment in exc.value.message


def test_manifest_rejects_unknown_top_level_fields(tmp_path: Path) -> None:
    root = _write_manifest(tmp_path, VALID_MANIFEST + "\nextra_field: nope\n")

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "extra_field" in exc.value.message
```

- [ ] **Step 2: Write failing fingerprint tests**

Create `tests/api/test_fingerprints.py` with:

```python
from __future__ import annotations

from pathlib import Path

from apps.api.fingerprints import fingerprint_prototype


def _prototype(tmp_path: Path) -> Path:
    root = tmp_path / "support_agent"
    (root / "evals").mkdir(parents=True)
    (root / "prototype.yaml").write_text("name: support_agent\n")
    (root / "prototype.py").write_text("async def run_chat(message, deps):\n    return message\n")
    (root / "evals" / "cases.yaml").write_text("cases: []\n")
    return root


def test_fingerprint_is_stable_for_same_files(tmp_path: Path) -> None:
    root = _prototype(tmp_path)

    first = fingerprint_prototype(root)
    second = fingerprint_prototype(root)

    assert first.fingerprint == second.fingerprint
    assert first.source_snapshot["files"] == second.source_snapshot["files"]


def test_fingerprint_changes_when_source_changes(tmp_path: Path) -> None:
    root = _prototype(tmp_path)
    first = fingerprint_prototype(root)

    (root / "prototype.py").write_text("async def run_chat(message, deps):\n    return 'changed'\n")
    second = fingerprint_prototype(root)

    assert first.fingerprint != second.fingerprint
```

- [ ] **Step 3: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/api/test_manifest.py tests/api/test_fingerprints.py -v
```

Expected: FAIL because manifest and fingerprint modules do not exist.

- [ ] **Step 4: Implement manifest validation**

Create `apps/api/manifest.py` with these public models and functions:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Protocol

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from platform_sdk.errors import PlatformError


NAME_RE = re.compile(r"^[a-z0-9_]+$")
NAMESPACE_RE = re.compile(r"^[a-z0-9_]+\\.[a-z0-9_]+\\.[a-z0-9_]+$")
ALLOWED_TOP_LEVEL = {
    "name",
    "namespace",
    "display_name",
    "owner",
    "environment",
    "model_alias",
    "risk_level",
    "data_classification",
    "auth_required",
    "tools",
    "evaluation",
    "dashboard",
    "promotion",
    "extensions",
}


class MetadataLookup(Protocol):
    def owner_exists(self, actor_id: str) -> bool:
        raise NotImplementedError

    def model_alias_enabled(self, alias: str) -> bool:
        raise NotImplementedError

    def connector_enabled(self, connector_name: str) -> bool:
        raise NotImplementedError


@dataclass(frozen=True)
class ManifestLookup:
    lookup: MetadataLookup

    def owner_exists(self, actor_id: str) -> bool:
        return self.lookup.owner_exists(actor_id)

    def model_alias_enabled(self, alias: str) -> bool:
        return self.lookup.model_alias_enabled(alias)

    def connector_enabled(self, connector_name: str) -> bool:
        return self.lookup.connector_enabled(connector_name)


class ToolManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    kind: str
    mode: str
    connector_name: str = Field(default="")
    connector_action: str = Field(default="")

    @model_validator(mode="after")
    def split_tool_name(self) -> "ToolManifest":
        if "." not in self.name:
            raise ValueError("tool name must use connector.action syntax")
        connector, action = self.name.split(".", 1)
        object.__setattr__(self, "connector_name", connector)
        object.__setattr__(self, "connector_action", action)
        return self


class EvaluationManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack: str
    minimum_cases: int
    latency_threshold_ms: int


class DashboardManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_manual_minutes: int


class PromotionManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: str
    notes: str


class PrototypeManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    namespace: str
    display_name: str
    owner: str
    environment: str
    model_alias: str
    risk_level: str
    data_classification: str
    auth_required: bool
    tools: list[ToolManifest]
    evaluation: EvaluationManifest
    dashboard: DashboardManifest
    promotion: PromotionManifest
    extensions: dict[str, object] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not NAME_RE.match(value):
            raise ValueError("name must use lowercase letters, numbers, and underscores")
        return value

    @field_validator("namespace")
    @classmethod
    def validate_namespace(cls, value: str) -> str:
        if not NAMESPACE_RE.match(value):
            raise ValueError("namespace must match domain.workflow.asset")
        return value


def _configuration_error(message: str, details: dict[str, object]) -> PlatformError:
    return PlatformError(
        error_code="CONFIGURATION_ERROR",
        message=message,
        component="manifest",
        retryable=False,
        details=details,
    )


def load_and_validate_manifest(prototype_root: Path, lookup: ManifestLookup) -> PrototypeManifest:
    path = prototype_root / "prototype.yaml"
    raw = yaml.safe_load(path.read_text()) or {}
    unknown_fields = sorted(set(raw) - ALLOWED_TOP_LEVEL)
    if unknown_fields:
        raise _configuration_error(
            f"Unknown top-level manifest fields: {', '.join(unknown_fields)}",
            {"fields": unknown_fields},
        )

    try:
        manifest = PrototypeManifest.model_validate(raw)
    except Exception as exc:
        raise _configuration_error(str(exc), {"path": str(path)}) from exc

    if manifest.name != prototype_root.name:
        raise _configuration_error("manifest name must match prototype directory", {"name": manifest.name})
    if manifest.environment != "dev":
        raise _configuration_error("environment must be dev", {"environment": manifest.environment})
    if manifest.risk_level not in {"low", "medium", "high"}:
        raise _configuration_error("risk_level must be low, medium, or high", {"risk_level": manifest.risk_level})
    if manifest.promotion.target not in {"local_only", "team_hardening_candidate", "ready_for_uat_spec"}:
        raise _configuration_error("promotion.target is not allowed", {"target": manifest.promotion.target})
    if manifest.evaluation.minimum_cases < 5:
        raise _configuration_error("evaluation.minimum_cases must be at least 5", {"minimum_cases": manifest.evaluation.minimum_cases})
    if not lookup.owner_exists(manifest.owner):
        raise _configuration_error("owner does not exist in local identities", {"owner": manifest.owner})
    if not lookup.model_alias_enabled(manifest.model_alias):
        raise _configuration_error("model_alias is unknown or disabled", {"model_alias": manifest.model_alias})

    for tool in manifest.tools:
        if tool.mode not in {"read", "proposed_write", "local_custom_event"}:
            raise _configuration_error("tool mode is not allowed", {"tool": tool.name, "mode": tool.mode})
        if tool.mode == "write":
            raise _configuration_error("raw write mode is not allowed", {"tool": tool.name})
        if not lookup.connector_enabled(tool.connector_name):
            raise _configuration_error("connector is unknown or disabled", {"connector": tool.connector_name})

    return manifest
```

- [ ] **Step 5: Implement fingerprinting**

Create `apps/api/fingerprints.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path


@dataclass(frozen=True)
class PrototypeFingerprint:
    fingerprint: str
    source_snapshot: dict[str, object]


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def fingerprint_prototype(prototype_root: Path) -> PrototypeFingerprint:
    relative_paths = [
        Path("prototype.yaml"),
        Path("prototype.py"),
        Path("evals/cases.yaml"),
    ]
    files: list[dict[str, str]] = []
    overall = hashlib.sha256()
    for relative_path in relative_paths:
        absolute = prototype_root / relative_path
        file_digest = _digest_file(absolute)
        path_text = relative_path.as_posix()
        files.append({"path": path_text, "sha256": file_digest})
        overall.update(path_text.encode("utf-8"))
        overall.update(file_digest.encode("utf-8"))
    return PrototypeFingerprint(
        fingerprint=overall.hexdigest(),
        source_snapshot={"schema_version": "1", "files": files},
    )
```

- [ ] **Step 6: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/api/test_manifest.py tests/api/test_fingerprints.py -v
```

Expected: all manifest and fingerprint tests pass.

- [ ] **Step 7: Commit**

Run:

```bash
git add apps/api/manifest.py apps/api/fingerprints.py tests/api/test_manifest.py tests/api/test_fingerprints.py
git commit -m "feat: validate prototype manifests"
```

## Task 4: Dry-Run Prototype Import

**Files:**
- Create: `apps/api/prototype_loader.py`
- Test: `tests/api/test_prototype_loader.py`

- [ ] **Step 1: Write failing dry-run import tests**

Create `tests/api/test_prototype_loader.py` with:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from apps.api.prototype_loader import dry_run_import, load_runtime_entrypoint
from platform_sdk.errors import PlatformError


def _write_module(root: Path, source: str) -> None:
    root.mkdir()
    (root / "prototype.py").write_text(source)


def test_dry_run_import_allows_entrypoint_definition(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(
        root,
        "async def run_chat(message, deps):\n"
        "    return message\n",
    )

    module = dry_run_import(root)

    assert hasattr(module, "run_chat")


def test_dry_run_import_rejects_missing_entrypoint(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(root, "VALUE = 1\n")

    with pytest.raises(PlatformError) as exc:
        dry_run_import(root)

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "run_chat" in exc.value.message


def test_runtime_loader_returns_entrypoint(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(
        root,
        "async def run_chat(message, deps):\n"
        "    return f'echo: {message}'\n",
    )

    entrypoint = load_runtime_entrypoint(root)

    assert entrypoint.__name__ == "run_chat"
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/api/test_prototype_loader.py -v
```

Expected: FAIL because the prototype loader module does not exist.

- [ ] **Step 3: Implement prototype loader**

Create `apps/api/prototype_loader.py` with:

```python
from __future__ import annotations

import importlib.util
import inspect
import os
from pathlib import Path
from types import ModuleType
from uuid import uuid4

from platform_sdk.errors import PlatformError


def _configuration_error(message: str, prototype_root: Path) -> PlatformError:
    return PlatformError(
        error_code="CONFIGURATION_ERROR",
        message=message,
        component="prototype_loader",
        retryable=False,
        details={"prototype_root": str(prototype_root)},
    )


def _import_module(prototype_root: Path) -> ModuleType:
    path = prototype_root / "prototype.py"
    if not path.exists():
        raise _configuration_error("prototype.py is required", prototype_root)
    module_name = f"platform_prototype_{prototype_root.name}_{uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise _configuration_error("prototype.py could not be imported", prototype_root)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _entrypoint(module: ModuleType, prototype_root: Path):
    run_chat = getattr(module, "run_chat", None)
    if run_chat is None or not inspect.iscoroutinefunction(run_chat):
        raise _configuration_error("prototype.py must define async run_chat(message, deps)", prototype_root)
    return run_chat


def dry_run_import(prototype_root: Path) -> ModuleType:
    previous = os.environ.get("PLATFORM_REGISTRATION_DRY_RUN")
    os.environ["PLATFORM_REGISTRATION_DRY_RUN"] = "1"
    try:
        module = _import_module(prototype_root)
        _entrypoint(module, prototype_root)
        return module
    finally:
        if previous is None:
            os.environ.pop("PLATFORM_REGISTRATION_DRY_RUN", None)
        else:
            os.environ["PLATFORM_REGISTRATION_DRY_RUN"] = previous


def load_runtime_entrypoint(prototype_root: Path):
    module = _import_module(prototype_root)
    return _entrypoint(module, prototype_root)
```

- [ ] **Step 4: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/api/test_prototype_loader.py -v
```

Expected: all prototype loader tests pass.

- [ ] **Step 5: Commit**

Run:

```bash
git add apps/api/prototype_loader.py tests/api/test_prototype_loader.py
git commit -m "feat: add prototype dry-run import"
```

## Task 5: Supabase Store And Registration Service

**Files:**
- Create: `apps/api/storage/__init__.py`
- Create: `apps/api/storage/supabase_store.py`
- Create: `apps/api/services/__init__.py`
- Create: `apps/api/services/registration.py`
- Test: `tests/api/test_registration_api.py`

- [ ] **Step 1: Write failing registration API tests with fake service**

Create `tests/api/test_registration_api.py` with:

```python
from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeRegistrationService:
    def list_prototypes(self) -> list[dict[str, object]]:
        return [
            {
                "name": "support_agent",
                "namespace": "support.local.support_agent",
                "display_name": "Support Agent",
                "owner": "local_builder",
                "environment": "dev",
                "risk_level": "low",
                "enabled": True,
                "active_version_id": "version_123",
                "fingerprint": "abc123",
                "model_alias": "support.fast",
                "latest_registration_status": "active",
            }
        ]

    def register(self, name: str) -> dict[str, object]:
        assert name == "support_agent"
        return {
            "name": "support_agent",
            "namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "fingerprint": "abc123",
            "idempotent": False,
            "model_alias": "support.fast",
            "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
            "audit_event_id": "audit_123",
            "warnings": [],
        }


def test_list_prototypes_route(monkeypatch) -> None:
    app = api_main.app
    app.dependency_overrides[api_main.registration_service] = lambda: FakeRegistrationService()
    try:
        response = TestClient(app).get("/prototypes")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["prototypes"][0]["name"] == "support_agent"
    assert "secret" not in repr(response.json()).lower()


def test_register_prototype_route(monkeypatch) -> None:
    app = api_main.app
    app.dependency_overrides[api_main.registration_service] = lambda: FakeRegistrationService()
    try:
        response = TestClient(app).post("/prototypes/support_agent/register")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["prototype_version_id"] == "version_123"
    assert response.json()["litellm_virtual_key_ref"] == "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT"
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/api/test_registration_api.py -v
```

Expected: FAIL because routes and dependency functions do not exist.

- [ ] **Step 3: Implement Supabase store**

Create `apps/api/storage/__init__.py` with:

```python
"""Storage adapters for the Platform API."""
```

Create `apps/api/storage/supabase_store.py` with these exact public method names:

```python
from __future__ import annotations

import os
from typing import Any
from uuid import uuid4

from supabase import Client, create_client

from apps.api.manifest import MetadataLookup, PrototypeManifest
from platform_sdk.errors import PlatformError


class SupabasePlatformStore(MetadataLookup):
    def __init__(self, client: Client) -> None:
        self.client = client

    @classmethod
    def from_env(cls) -> "SupabasePlatformStore":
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

    def list_prototypes(self) -> list[dict[str, Any]]:
        response = self.client.table("prototypes").select("*").order("name").execute()
        return response.data or []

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

        self.client.table("prototypes").upsert(
            {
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
                "active_version_id": version_id,
            },
            on_conflict="name",
        ).execute()

        if not idempotent_version:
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

            self.client.table("prototype_model_routes").insert(
                {
                    "route_id": route_id,
                    "prototype_name": manifest.name,
                    "prototype_version_id": version_id,
                    "model_alias": manifest.model_alias,
                    "litellm_virtual_key_ref": key_ref,
                    "enabled": True,
                }
            ).execute()

            for tool in manifest.tools:
                self.client.table("prototype_tools").insert(
                    {
                        "prototype_tool_id": f"tool_{uuid4().hex}",
                        "prototype_name": manifest.name,
                        "prototype_version_id": version_id,
                        "tool_name": tool.name,
                        "tool_kind": tool.kind,
                        "tool_mode": tool.mode,
                        "connector_name": tool.connector_name,
                        "connector_action": tool.connector_action,
                    }
                ).execute()

        route = self.route_for_version(version_id)
        return {
            "prototype_version_id": version_id,
            "route_id": route["route_id"],
            "litellm_virtual_key_ref": route["litellm_virtual_key_ref"],
        }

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
```

- [ ] **Step 4: Implement registration service**

Create `apps/api/services/__init__.py` with:

```python
"""Platform API service layer."""
```

Create `apps/api/services/registration.py` with:

```python
from __future__ import annotations

from pathlib import Path

from apps.api.fingerprints import fingerprint_prototype
from apps.api.manifest import ManifestLookup, load_and_validate_manifest
from apps.api.prototype_loader import dry_run_import
from apps.api.storage.supabase_store import SupabasePlatformStore


class RegistrationService:
    def __init__(self, store: SupabasePlatformStore, prototypes_root: Path) -> None:
        self.store = store
        self.prototypes_root = prototypes_root

    def list_prototypes(self) -> list[dict[str, object]]:
        rows = self.store.list_prototypes()
        return [
            {
                "name": row["name"],
                "namespace": row["namespace"],
                "display_name": row["display_name"],
                "owner": row["owner_actor_id"],
                "environment": row.get("environment", "dev"),
                "risk_level": row["risk_level"],
                "enabled": row.get("enabled", True),
                "active_version_id": row.get("active_version_id"),
                "fingerprint": None,
                "model_alias": row["model_alias"],
                "latest_registration_status": "active" if row.get("active_version_id") else "seeded",
            }
            for row in rows
        ]

    def register(self, name: str) -> dict[str, object]:
        prototype_root = self.prototypes_root / name
        manifest = load_and_validate_manifest(prototype_root, ManifestLookup(self.store))
        fingerprint = fingerprint_prototype(prototype_root)
        existing = self.store.version_by_fingerprint(manifest.name, fingerprint.fingerprint)
        dry_run_import(prototype_root)
        registration = self.store.upsert_registration(
            manifest=manifest,
            fingerprint=fingerprint.fingerprint,
            source_snapshot=fingerprint.source_snapshot,
            idempotent_version=existing,
        )
        audit_event_id = self.store.insert_audit_event(
            {
                "event_type": "prototype.registration",
                "prototype_name": manifest.name,
                "prototype_namespace": manifest.namespace,
                "prototype_version_id": registration["prototype_version_id"],
                "actor_id": manifest.owner,
                "environment": manifest.environment,
                "status": "succeeded",
                "metadata_snapshot": {
                    "schema_version": "1",
                    "fingerprint": fingerprint.fingerprint,
                    "idempotent": existing is not None,
                },
            }
        )
        return {
            "name": manifest.name,
            "namespace": manifest.namespace,
            "prototype_version_id": registration["prototype_version_id"],
            "fingerprint": fingerprint.fingerprint,
            "idempotent": existing is not None,
            "model_alias": manifest.model_alias,
            "litellm_virtual_key_ref": registration["litellm_virtual_key_ref"],
            "audit_event_id": audit_event_id,
            "warnings": [],
        }
```

- [ ] **Step 5: Add registration dependencies and routes**

Modify `apps/api/main.py` by adding imports and route functions while keeping existing health/readiness/config/metrics routes:

```python
from pathlib import Path

from fastapi import Depends, HTTPException

from apps.api.services.registration import RegistrationService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


REPO_ROOT = Path(__file__).resolve().parents[2]


def platform_store() -> SupabasePlatformStore:
    return SupabasePlatformStore.from_env()


def registration_service(store: SupabasePlatformStore = Depends(platform_store)) -> RegistrationService:
    return RegistrationService(store=store, prototypes_root=REPO_ROOT / "prototypes")


def _raise_platform_error(error: PlatformError) -> None:
    status = 400
    if error.error_code in {"AUTH_REQUIRED", "AUTH_DENIED"}:
        status = 403
    raise HTTPException(status_code=status, detail=error.to_dict()["error"])


@app.get("/prototypes")
def list_prototypes(service: RegistrationService = Depends(registration_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/prototypes").inc()
    try:
        return {"prototypes": service.list_prototypes()}
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/prototypes/{name}/register")
def register_prototype(name: str, service: RegistrationService = Depends(registration_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/prototypes/register").inc()
    try:
        return service.register(name)
    except PlatformError as exc:
        _raise_platform_error(exc)
```

- [ ] **Step 6: Run registration API tests and verify they pass**

Run:

```bash
uv run pytest tests/api/test_registration_api.py -v
```

Expected: all registration route tests pass.

- [ ] **Step 7: Extend live Supabase integration test for registration**

Append this test to `tests/integration/test_sdk_prototype_runs_supabase.py`:

```python
def test_register_support_agent_writes_version_route_and_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.api.services.registration import RegistrationService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    store = SupabasePlatformStore(_supabase())
    service = RegistrationService(store=store, prototypes_root=Path("prototypes"))

    result = service.register("support_agent")
    repeated = service.register("support_agent")

    assert result["name"] == "support_agent"
    assert result["model_alias"] == "support.fast"
    assert result["litellm_virtual_key_ref"] == "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT"
    assert repeated["prototype_version_id"] == result["prototype_version_id"]
    assert repeated["idempotent"] is True

    versions = (
        store.client.table("prototype_versions")
        .select("prototype_version_id,fingerprint,status")
        .eq("prototype_version_id", result["prototype_version_id"])
        .execute()
    )
    audits = (
        store.client.table("audit_events")
        .select("event_type,prototype_version_id,status")
        .eq("prototype_version_id", result["prototype_version_id"])
        .eq("event_type", "prototype.registration")
        .execute()
    )

    assert versions.data[0]["status"] == "active"
    assert audits.data
```

Add `from pathlib import Path` to the top of that test file if it is not already present.

- [ ] **Step 8: Run live registration test and verify it passes**

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected: live schema and registration tests pass when Supabase env vars are set.

- [ ] **Step 9: Commit**

Run:

```bash
git add apps/api/storage apps/api/services apps/api/main.py tests/api/test_registration_api.py tests/integration/test_sdk_prototype_runs_supabase.py
git commit -m "feat: register prototypes in supabase"
```

## Task 6: Prototype CLI Commands

**Files:**
- Create: `apps/cli/prototype.py`
- Modify: `apps/cli/main.py`
- Test: `tests/cli/test_main.py`
- Test: `tests/cli/test_prototype.py`

- [ ] **Step 1: Extend parser and dispatch tests**

Append to `tests/cli/test_main.py`:

```python
def test_parser_accepts_prototype_subcommands() -> None:
    parser = build_parser()

    register = parser.parse_args(["prototype", "register", "support_agent"])
    listing = parser.parse_args(["prototype", "list"])

    assert register.command == "prototype"
    assert register.prototype_command == "register"
    assert register.name == "support_agent"
    assert listing.command == "prototype"
    assert listing.prototype_command == "list"
```

- [ ] **Step 2: Write failing CLI command tests**

Create `tests/cli/test_prototype.py` with:

```python
from __future__ import annotations

from apps.cli.prototype import prototype_list, prototype_register


class FakeRegistrationService:
    def list_prototypes(self) -> list[dict[str, object]]:
        return [
            {
                "name": "support_agent",
                "namespace": "support.local.support_agent",
                "model_alias": "support.fast",
                "active_version_id": "version_123",
            }
        ]

    def register(self, name: str) -> dict[str, object]:
        return {
            "name": name,
            "namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "fingerprint": "abc123",
            "idempotent": False,
            "model_alias": "support.fast",
            "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
            "audit_event_id": "audit_123",
            "warnings": [],
        }


def test_prototype_list_prints_registered_prototypes(capsys) -> None:
    exit_code = prototype_list(service=FakeRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "support_agent" in captured.out
    assert "support.fast" in captured.out


def test_prototype_register_prints_version_and_audit(capsys) -> None:
    exit_code = prototype_register("support_agent", service=FakeRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "version_123" in captured.out
    assert "audit_123" in captured.out
    assert "sk-" not in captured.out
```

- [ ] **Step 3: Run CLI tests and verify they fail**

Run:

```bash
uv run pytest tests/cli/test_main.py tests/cli/test_prototype.py -v
```

Expected: FAIL because prototype parser and command handlers do not exist.

- [ ] **Step 4: Implement prototype CLI handlers**

Create `apps/cli/prototype.py` with:

```python
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from apps.api.services.registration import RegistrationService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


class RegistrationServiceProtocol(Protocol):
    def list_prototypes(self) -> list[dict[str, object]]:
        raise NotImplementedError

    def register(self, name: str) -> dict[str, object]:
        raise NotImplementedError


def _default_service() -> RegistrationService:
    root = Path(__file__).resolve().parents[2]
    return RegistrationService(
        store=SupabasePlatformStore.from_env(),
        prototypes_root=root / "prototypes",
    )


def _print_error(error: PlatformError) -> None:
    body = error.to_dict()["error"]
    print(f"issue {body['error_code']}: {body['message']}")


def prototype_list(service: RegistrationServiceProtocol | None = None) -> int:
    selected = service or _default_service()
    try:
        prototypes = selected.list_prototypes()
    except PlatformError as exc:
        _print_error(exc)
        return 1

    print("name namespace model_alias active_version_id")
    for prototype in prototypes:
        print(
            f"{prototype['name']} {prototype['namespace']} "
            f"{prototype['model_alias']} {prototype.get('active_version_id')}"
        )
    return 0


def prototype_register(name: str, service: RegistrationServiceProtocol | None = None) -> int:
    selected = service or _default_service()
    try:
        result = selected.register(name)
    except PlatformError as exc:
        _print_error(exc)
        return 1

    print(f"registered {result['name']}")
    print(f"namespace {result['namespace']}")
    print(f"prototype_version_id {result['prototype_version_id']}")
    print(f"fingerprint {result['fingerprint']}")
    print(f"idempotent {result['idempotent']}")
    print(f"model_alias {result['model_alias']}")
    print(f"litellm_virtual_key_ref {result['litellm_virtual_key_ref']}")
    print(f"audit_event_id {result['audit_event_id']}")
    return 0
```

- [ ] **Step 5: Wire parser and dispatch**

Modify `apps/cli/main.py` to import `apps.cli.prototype`, add a `prototype` subparser, and dispatch:

```python
import apps.cli.prototype
```

Add inside `build_parser()` after the `dev` subcommands:

```python
    prototype = subcommands.add_parser("prototype", help="Manage local prototypes")
    prototype_subcommands = prototype.add_subparsers(dest="prototype_command", required=True)
    prototype_subcommands.add_parser("list")
    register = prototype_subcommands.add_parser("register")
    register.add_argument("name")
```

Add inside `main()` after the `dev` dispatch block:

```python
    if args.command == "prototype":
        if args.prototype_command == "list":
            return apps.cli.prototype.prototype_list()
        if args.prototype_command == "register":
            return apps.cli.prototype.prototype_register(args.name)
```

- [ ] **Step 6: Run CLI tests and verify they pass**

Run:

```bash
uv run pytest tests/cli/test_main.py tests/cli/test_prototype.py -v
```

Expected: all CLI parser and prototype command tests pass.

- [ ] **Step 7: Commit**

Run:

```bash
git add apps/cli/main.py apps/cli/prototype.py tests/cli/test_main.py tests/cli/test_prototype.py
git commit -m "feat: add prototype cli commands"
```

## Task 7: Run Creation, Message Execution, And Read Model

**Files:**
- Create: `apps/api/schemas.py`
- Create: `apps/api/services/runs.py`
- Modify: `apps/api/storage/supabase_store.py`
- Modify: `apps/api/main.py`
- Create: `prototypes/support_agent/prototype.py`
- Test: `tests/api/test_run_api.py`
- Test: `tests/integration/test_sdk_prototype_runs_supabase.py`

- [ ] **Step 1: Write failing run API route tests with fake service**

Create `tests/api/test_run_api.py` with:

```python
from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeRunService:
    def create_run(self, prototype_name: str, actor_id: str, session_id: str | None, prototype_version_id: str | None):
        return {
            "prototype_run_id": "run_123",
            "trace_id": "trace_123",
            "prototype_version_id": "version_123",
            "session_id": "session_123",
            "model_alias": "support.fast",
            "status": "created",
        }

    async def execute_message(self, run_id: str, message: str):
        return {
            "prototype_run_id": run_id,
            "message_id": "msg_assistant",
            "assistant_message": "Support response",
            "model_call_id": "model_call_123",
            "status": "succeeded",
        }

    def read_run(self, run_id: str):
        return {
            "prototype_run_id": run_id,
            "trace_id": "trace_123",
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Support response"}],
            "model_calls": [{"model_call_id": "model_call_123", "model_alias": "support.fast"}],
            "audit_event_ids": ["audit_123"],
        }


def test_create_run_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).post(
            "/runs",
            json={"prototype_name": "support_agent", "actor_id": "local_builder"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["prototype_run_id"] == "run_123"


def test_execute_message_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).post("/runs/run_123/messages", json={"message": "hello"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["assistant_message"] == "Support response"


def test_read_run_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.run_service] = lambda: FakeRunService()
    try:
        response = TestClient(app).get("/runs/run_123")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["model_calls"][0]["model_alias"] == "support.fast"
```

- [ ] **Step 2: Run route tests and verify they fail**

Run:

```bash
uv run pytest tests/api/test_run_api.py -v
```

Expected: FAIL because run routes and dependency functions do not exist.

- [ ] **Step 3: Add request schemas**

Create `apps/api/schemas.py` with:

```python
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prototype_name: str
    actor_id: str
    session_id: str | None = None
    prototype_version_id: str | None = None


class ExecuteMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1)
```

- [ ] **Step 4: Extend Supabase store for runs**

Add these methods to `SupabasePlatformStore`:

```python
from datetime import datetime, timezone


    def actor_has_permission(self, prototype_name: str, actor_id: str, permission: str) -> bool:
        response = (
            self.client.table("prototype_permissions")
            .select("prototype_name,actor_id,permission")
            .eq("prototype_name", prototype_name)
            .eq("actor_id", actor_id)
            .eq("permission", permission)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def active_prototype(self, prototype_name: str) -> dict[str, Any] | None:
        response = self.client.table("prototypes").select("*").eq("name", prototype_name).limit(1).execute()
        return response.data[0] if response.data else None

    def version_by_id(self, version_id: str) -> dict[str, Any] | None:
        response = self.client.table("prototype_versions").select("*").eq("prototype_version_id", version_id).limit(1).execute()
        return response.data[0] if response.data else None

    def ensure_session(self, session_id: str, actor_id: str, environment: str) -> None:
        self.client.table("local_sessions").upsert(
            {"session_id": session_id, "actor_id": actor_id, "environment": environment},
            on_conflict="session_id",
        ).execute()

    def insert_run(self, row: dict[str, Any]) -> None:
        self.client.table("prototype_runs").insert(row).execute()

    def update_run_status(self, run_id: str, status: str, error_code: str | None = None) -> None:
        payload: dict[str, Any] = {"status": status, "error_code": error_code}
        if status in {"succeeded", "failed", "cancelled"}:
            payload["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.client.table("prototype_runs").update(payload).eq("prototype_run_id", run_id).execute()

    def run_by_id(self, run_id: str) -> dict[str, Any] | None:
        response = self.client.table("prototype_runs").select("*").eq("prototype_run_id", run_id).limit(1).execute()
        return response.data[0] if response.data else None

    def insert_message(self, row: dict[str, Any]) -> None:
        self.client.table("chat_messages").insert(row).execute()

    def insert_model_call(self, row: dict[str, Any]) -> None:
        self.client.table("model_calls").insert(row).execute()

    def messages_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = self.client.table("chat_messages").select("*").eq("prototype_run_id", run_id).order("created_at").execute()
        return response.data or []

    def model_calls_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = self.client.table("model_calls").select("*").eq("prototype_run_id", run_id).order("started_at").execute()
        return response.data or []

    def audit_events_for_run(self, run_id: str) -> list[dict[str, Any]]:
        response = self.client.table("audit_events").select("audit_event_id").eq("prototype_run_id", run_id).order("created_at").execute()
        return response.data or []
```

- [ ] **Step 5: Implement run service**

Create `apps/api/services/runs.py` with:

```python
from __future__ import annotations

import inspect
from pathlib import Path
from uuid import uuid4

from apps.api.prototype_loader import load_runtime_entrypoint
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk import PlatformDeps, platform_context
from platform_sdk.errors import PlatformError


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
        prototype = self.store.active_prototype(prototype_name)
        if prototype is None or not prototype.get("enabled", True):
            raise PlatformError("POLICY_DENIED", "Prototype is unknown or disabled", "runs", details={"prototype_name": prototype_name})
        if not self.store.owner_exists(actor_id):
            raise PlatformError("AUTH_DENIED", "Actor is unknown", "runs", details={"actor_id": actor_id})
        if not self.store.actor_has_permission(prototype_name, actor_id, "chat"):
            raise PlatformError("AUTH_DENIED", "Actor lacks chat permission", "runs", details={"actor_id": actor_id})

        version_id = prototype_version_id or prototype.get("active_version_id")
        if not version_id:
            raise PlatformError("CONFIGURATION_ERROR", "Prototype has no active version", "runs", details={"prototype_name": prototype_name})
        version = self.store.version_by_id(version_id)
        if version is None or version["status"] != "active":
            raise PlatformError("CONFIGURATION_ERROR", "Prototype version is not active", "runs", details={"prototype_version_id": version_id})
        route = self.store.route_for_version(version_id)
        session = session_id or f"session_{uuid4().hex}"
        run_id = f"run_{uuid4().hex}"
        trace_id = f"trace_{uuid4().hex}"

        self.store.ensure_session(session, actor_id, prototype.get("environment", "dev"))
        self.store.insert_run(
            {
                "prototype_run_id": run_id,
                "trace_id": trace_id,
                "prototype_name": prototype_name,
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version_id,
                "actor_id": actor_id,
                "session_id": session,
                "environment": prototype.get("environment", "dev"),
                "model_alias": route["model_alias"],
                "route_id": route["route_id"],
                "status": "created",
            }
        )
        self.store.insert_audit_event(
            {
                "event_type": "prototype_run.created",
                "prototype_name": prototype_name,
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version_id,
                "prototype_run_id": run_id,
                "actor_id": actor_id,
                "trace_id": trace_id,
                "environment": prototype.get("environment", "dev"),
                "status": "succeeded",
                "metadata_snapshot": {"schema_version": "1"},
            }
        )
        return {
            "prototype_run_id": run_id,
            "trace_id": trace_id,
            "prototype_version_id": version_id,
            "session_id": session,
            "model_alias": route["model_alias"],
            "status": "created",
        }

    async def execute_message(self, run_id: str, message: str) -> dict[str, object]:
        run = self.store.run_by_id(run_id)
        if run is None:
            raise PlatformError("CONFIGURATION_ERROR", "Run is unknown", "runs", details={"prototype_run_id": run_id})
        route = self.store.route_for_version(run["prototype_version_id"])
        user_message_id = f"msg_{uuid4().hex}"
        assistant_message_id = f"msg_{uuid4().hex}"
        model_call_id = f"model_call_{uuid4().hex}"

        self.store.update_run_status(run_id, "running")
        self.store.insert_message(
            {
                "message_id": user_message_id,
                "prototype_run_id": run_id,
                "role": "user",
                "content_redacted": message,
                "metadata_snapshot": {"schema_version": "1"},
                "status": "succeeded",
            }
        )
        self.store.insert_model_call(
            {
                "model_call_id": model_call_id,
                "prototype_run_id": run_id,
                "prototype_version_id": run["prototype_version_id"],
                "actor_id": run["actor_id"],
                "trace_id": run["trace_id"],
                "model_alias": run["model_alias"],
                "route_id": run["route_id"],
                "litellm_virtual_key_ref": route["litellm_virtual_key_ref"],
                "status": "attempted",
                "request_metadata": {"schema_version": "1"},
                "response_metadata": {"schema_version": "1"},
            }
        )

        deps = PlatformDeps(
            prototype_run_id=run_id,
            trace_id=run["trace_id"],
            prototype_namespace=run["prototype_namespace"],
            prototype_version_id=run["prototype_version_id"],
            environment=run["environment"],
            actor_id=run["actor_id"],
            session_id=run["session_id"],
            model_alias=run["model_alias"],
            permission_snapshot_id=f"perm_{run['prototype_version_id']}",
            litellm_virtual_key_ref=route["litellm_virtual_key_ref"],
            mlflow_run_id=run.get("mlflow_run_id"),
            mlflow_trace_id=run.get("mlflow_trace_id"),
        )
        entrypoint = load_runtime_entrypoint(self.prototypes_root / run["prototype_name"])
        try:
            with platform_context(deps):
                result = entrypoint(message, deps)
                if inspect.isawaitable(result):
                    result = await result
            assistant_message = str(result)
            self.store.insert_message(
                {
                    "message_id": assistant_message_id,
                    "prototype_run_id": run_id,
                    "role": "assistant",
                    "content_redacted": assistant_message,
                    "metadata_snapshot": {"schema_version": "1"},
                    "status": "succeeded",
                }
            )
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
                    "metadata_snapshot": {"schema_version": "1", "model_call_id": model_call_id},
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
            self.store.update_run_status(run_id, "failed", exc.error_code)
            raise

    def read_run(self, run_id: str) -> dict[str, object]:
        run = self.store.run_by_id(run_id)
        if run is None:
            raise PlatformError("CONFIGURATION_ERROR", "Run is unknown", "runs", details={"prototype_run_id": run_id})
        return {
            **run,
            "messages": self.store.messages_for_run(run_id),
            "model_calls": self.store.model_calls_for_run(run_id),
            "audit_event_ids": [row["audit_event_id"] for row in self.store.audit_events_for_run(run_id)],
        }
```

- [ ] **Step 6: Add run dependencies and routes**

Modify `apps/api/main.py`:

```python
from apps.api.schemas import CreateRunRequest, ExecuteMessageRequest
from apps.api.services.runs import RunService
```

Add dependency:

```python
def run_service(store: SupabasePlatformStore = Depends(platform_store)) -> RunService:
    return RunService(store=store, prototypes_root=REPO_ROOT / "prototypes")
```

Add routes:

```python
@app.post("/runs")
def create_run(request: CreateRunRequest, service: RunService = Depends(run_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs").inc()
    try:
        return service.create_run(
            prototype_name=request.prototype_name,
            actor_id=request.actor_id,
            session_id=request.session_id,
            prototype_version_id=request.prototype_version_id,
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.post("/runs/{run_id}/messages")
async def execute_message(
    run_id: str,
    request: ExecuteMessageRequest,
    service: RunService = Depends(run_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/messages").inc()
    try:
        return await service.execute_message(run_id=run_id, message=request.message)
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.get("/runs/{run_id}")
def read_run(run_id: str, service: RunService = Depends(run_service)) -> dict[str, object]:
    REQUESTS.labels(endpoint="/runs/read").inc()
    try:
        return service.read_run(run_id)
    except PlatformError as exc:
        _raise_platform_error(exc)
```

- [ ] **Step 7: Add starter prototype runtime code**

Create `prototypes/support_agent/prototype.py` with:

```python
from __future__ import annotations

from pydantic_ai import Agent

from platform_sdk import PlatformDeps, platform_model


async def run_chat(message: str, deps: PlatformDeps) -> str:
    agent = Agent(
        platform_model("support.fast"),
        deps_type=PlatformDeps,
        instructions="You are a helpful local support agent. Keep responses concise.",
    )
    result = await agent.run(message, deps=deps)
    return str(result.output)
```

- [ ] **Step 8: Run route tests and verify they pass**

Run:

```bash
uv run pytest tests/api/test_run_api.py -v
```

Expected: all run route tests pass.

- [ ] **Step 9: Extend live integration test for run creation and read model**

Append this test to `tests/integration/test_sdk_prototype_runs_supabase.py`:

```python
def test_create_run_writes_supabase_records() -> None:
    from apps.api.services.registration import RegistrationService
    from apps.api.services.runs import RunService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    store = SupabasePlatformStore(_supabase())
    RegistrationService(store=store, prototypes_root=Path("prototypes")).register("support_agent")
    service = RunService(store=store, prototypes_root=Path("prototypes"))

    run = service.create_run(
        prototype_name="support_agent",
        actor_id="local_builder",
        session_id=None,
        prototype_version_id=None,
    )
    read_model = service.read_run(run["prototype_run_id"])

    assert run["status"] == "created"
    assert read_model["prototype_run_id"] == run["prototype_run_id"]
    assert read_model["model_alias"] == "support.fast"
    assert read_model["audit_event_ids"]
```

- [ ] **Step 10: Run live integration test and verify it passes**

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected: schema, registration, and run creation tests pass with live local Supabase.

- [ ] **Step 11: Commit**

Run:

```bash
git add apps/api/schemas.py apps/api/services/runs.py apps/api/storage/supabase_store.py apps/api/main.py prototypes/support_agent/prototype.py tests/api/test_run_api.py tests/integration/test_sdk_prototype_runs_supabase.py
git commit -m "feat: create and read prototype runs"
```

## Task 8: Message Execution Acceptance And Failure Modes

**Files:**
- Modify: `apps/api/services/runs.py`
- Modify: `apps/api/storage/supabase_store.py`
- Modify: `tests/integration/test_sdk_prototype_runs_supabase.py`
- Modify: `tests/sdk/test_platform_model.py`

- [ ] **Step 1: Add SDK missing-context test**

Append to `tests/sdk/test_platform_model.py`:

```python
def test_platform_model_requires_run_context(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")

    with pytest.raises(PlatformError) as exc:
        platform_model("support.fast")

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "PlatformDeps" in exc.value.message
```

- [ ] **Step 2: Add live failure-mode tests**

Append to `tests/integration/test_sdk_prototype_runs_supabase.py`:

```python
def test_unknown_actor_fails_closed() -> None:
    from apps.api.services.runs import RunService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    store = SupabasePlatformStore(_supabase())
    service = RunService(store=store, prototypes_root=Path("prototypes"))

    with pytest.raises(Exception) as exc:
        service.create_run("support_agent", "missing_actor", None, None)

    assert "Actor is unknown" in str(exc.value)


def test_execute_message_records_failure_when_virtual_key_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.api.services.registration import RegistrationService
    from apps.api.services.runs import RunService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    monkeypatch.delenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")

    store = SupabasePlatformStore(_supabase())
    RegistrationService(store=store, prototypes_root=Path("prototypes")).register("support_agent")
    service = RunService(store=store, prototypes_root=Path("prototypes"))
    run = service.create_run("support_agent", "local_builder", None, None)

    with pytest.raises(Exception) as exc:
        import asyncio

        asyncio.run(service.execute_message(run["prototype_run_id"], "hello"))

    read_model = service.read_run(run["prototype_run_id"])
    assert "PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT" in str(exc.value)
    assert read_model["status"] == "failed"
    assert read_model["error_code"] == "CONFIGURATION_ERROR"
    assert read_model["messages"][0]["role"] == "user"
    assert read_model["model_calls"][0]["status"] == "attempted"
```

- [ ] **Step 3: Run targeted tests and verify failures**

Run:

```bash
uv run pytest tests/sdk/test_platform_model.py tests/integration/test_sdk_prototype_runs_supabase.py -m "not supabase_live" -v
```

Expected: SDK test passes or exposes the missing context behavior. Live tests are deselected by marker expression in this command.

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected before final fixes: live message failure test may fail because model-call status or run error code is not persisted correctly.

- [ ] **Step 4: Persist model-call failure status**

Add this method to `SupabasePlatformStore`:

```python
    def update_model_call_status(self, model_call_id: str, status: str, error_code: str | None = None) -> None:
        self.client.table("model_calls").update(
            {"status": status, "error_code": error_code}
        ).eq("model_call_id", model_call_id).execute()
```

In `RunService.execute_message`, inside the `except PlatformError as exc:` block, update model call status and audit before re-raising:

```python
            self.store.update_model_call_status(model_call_id, "failed", exc.error_code)
            self.store.insert_audit_event(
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
                    "error_code": exc.error_code,
                    "metadata_snapshot": {"schema_version": "1", "model_call_id": model_call_id},
                }
            )
```

When the model call completes successfully, add this before returning:

```python
            self.store.update_model_call_status(model_call_id, "succeeded")
```

- [ ] **Step 5: Run full fast tests**

Run:

```bash
uv run pytest tests/sdk tests/api tests/cli -v
```

Expected: all fast SDK, API, and CLI tests pass.

- [ ] **Step 6: Run live Supabase tests**

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected: all live Supabase tests pass when the local stack and env vars are configured.

- [ ] **Step 7: Commit**

Run:

```bash
git add apps/api/services/runs.py apps/api/storage/supabase_store.py tests/integration/test_sdk_prototype_runs_supabase.py tests/sdk/test_platform_model.py
git commit -m "fix: persist message execution failures"
```

## Task 9: Final Milestone Verification

**Files:**
- Modify only files needed to fix defects discovered by verification.

- [ ] **Step 1: Run all fast tests**

Run:

```bash
uv run pytest tests/sdk tests/api tests/cli tests/config -v
```

Expected: all selected tests pass.

- [ ] **Step 2: Run live local Supabase acceptance tests**

Run:

```bash
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Expected: all live Supabase tests pass with `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` set.

- [ ] **Step 3: Manually verify CLI registration path**

Run:

```bash
uv run platform prototype register support_agent
```

Expected output includes:

```text
registered support_agent
namespace support.local.support_agent
model_alias support.fast
litellm_virtual_key_ref env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT
```

Expected output does not include a value beginning with `sk-`.

- [ ] **Step 4: Manually verify API path**

Run:

```bash
uv run python -c "from fastapi.testclient import TestClient; from apps.api.main import app; c=TestClient(app); print(c.get('/prototypes').json())"
```

Expected: JSON contains `support_agent`, `support.fast`, and no secret values.

- [ ] **Step 5: Inspect working tree**

Run:

```bash
git status --short
```

Expected: only intentional Milestone 2 files are modified. Pre-existing archive/rebuild changes may still appear; do not revert them.

- [ ] **Step 6: Commit verification fixes**

If Step 1 through Step 4 required code changes, commit only Milestone 2 paths:

```bash
git add apps/api apps/cli platform_sdk prototypes/support_agent services/supabase/supabase/migrations services/supabase/supabase/seed.sql .env.example pyproject.toml tests
git commit -m "test: verify sdk prototype runs milestone"
```

If Step 1 through Step 4 passed without code changes, do not create an empty commit.

## Self-Review

Spec coverage:

- Supabase core schema is covered by Task 1.
- Manifest validation, fingerprinting, idempotent registration, and dry-run import are covered by Tasks 3, 4, and 5.
- `platform_model("support.fast")` with LiteLLM proxy and virtual-key reference is covered by Task 2.
- Prototype list/register, run creation, message execution, and run read routes are covered by Tasks 5 and 7.
- Live local Supabase acceptance is covered by Tasks 1, 5, 7, 8, and 9.

Execution notes:

- Use live local Supabase for accepted API/storage behavior.
- Use dependency overrides only for fast route-shape tests.
- Do not store LiteLLM virtual-key values in Supabase, audit events, API responses, CLI output, or test assertions.
- Do not implement Milestone 3 tool/auth/feedback behavior in this plan.
