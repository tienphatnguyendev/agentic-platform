# Evaluation Dashboards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Milestone 4 so `platform eval support_agent` runs governed MLflow GenAI evaluations through the same chat path and exposes platform-engineer dashboard/read-model views.

**Architecture:** The Platform API owns evaluation orchestration, Supabase state, dashboard read models, redaction, and governance checks. MLflow owns GenAI scoring and trace/evaluation evidence, with judge calls routed through LiteLLM when enabled. Streamlit becomes a thin Platform Engineer Console over API read models.

**Tech Stack:** Python 3.11, FastAPI, Pydantic v2, Supabase Python client, MLflow GenAI evaluation, Pydantic AI tracing/autologging, Streamlit, pytest, local Supabase migrations.

---

## Scope Check

This plan assumes Milestone 3 has landed according to `docs/superpowers/plans/2026-06-01-tools-auth-feedback.md`. In particular, the implementation expects these Milestone 3 surfaces:

- SDK runtime helpers: `requires_auth`, `current_user`, `get_database`, `get_service`, and `record_feedback`.
- Runtime adapter installed by `RunService`.
- Supabase tables and store helpers for `tool_calls`, `service_actions`, `service_action_decisions`, `feedback_events`, and `support_kb_documents`.
- API routes for action decisions, feedback, and eval-candidate marking.
- `GET /runs/{run_id}` read model including messages, model calls, tool calls, proposed actions, decisions, feedback, and audit IDs.
- Streamlit chat playground that already works for prototype/user selection, chat, action panels, feedback, and eval-candidate marking.

If those surfaces are absent, complete Milestone 3 first. Do not duplicate Milestone 3 code in this milestone.

## File Structure

Create or modify these files:

- `apps/api/evaluation/__init__.py` - evaluation package exports.
- `apps/api/evaluation/cases.py` - eval case schema, YAML loading, case filtering, and validation.
- `apps/api/services/evaluation_scoring.py` - deterministic platform-contract scorer over run evidence.
- `apps/api/services/mlflow_eval.py` - MLflow GenAI adapter, judge-mode handling, autolog setup, and normalized result objects.
- `apps/api/services/evaluations.py` - evaluation orchestration service that creates Supabase eval records and invokes the existing run path.
- `apps/api/services/dashboard.py` - dashboard summary/read-model service.
- `apps/api/schemas.py` - request/response schemas for evaluation and dashboard APIs.
- `apps/api/main.py` - evaluation and dashboard dependencies/routes.
- `apps/api/storage/supabase_store.py` - evaluation/dashboard persistence and query helpers.
- `apps/cli/evaluation.py` - `platform eval` CLI implementation.
- `apps/cli/dashboard.py` - `platform dashboard` CLI implementation.
- `apps/cli/main.py` - parser and dispatch additions.
- `apps/testbench/app.py` - Platform Engineer Console tabs over API endpoints.
- `prototypes/support_agent/evals/cases.yaml` - formal Milestone 4 eval pack schema.
- `services/supabase/supabase/migrations/0004_evaluation_dashboards.sql` - eval/dashboard tables and indexes.
- `tests/api/test_evaluation_cases.py` - eval case loader tests.
- `tests/api/test_evaluation_scoring.py` - platform contract scorer tests.
- `tests/api/test_mlflow_eval_adapter.py` - MLflow adapter tests with a fake MLflow module.
- `tests/api/test_evaluation_service.py` - EvalService orchestration tests.
- `tests/api/test_evaluations_api.py` - evaluation route tests.
- `tests/api/test_dashboard_api.py` - dashboard route tests.
- `tests/cli/test_eval_dashboard.py` - CLI parser and output tests.
- `tests/integration/test_evaluation_dashboards_supabase.py` - migration and live Supabase checks.
- `tests/testbench/test_platform_engineer_console_contract.py` - Streamlit source-contract test.

## Task 1: Eval Case Contract And Starter Pack

**Files:**
- Create: `apps/api/evaluation/__init__.py`
- Create: `apps/api/evaluation/cases.py`
- Modify: `prototypes/support_agent/evals/cases.yaml`
- Test: `tests/api/test_evaluation_cases.py`

- [ ] **Step 1: Write failing eval case loader tests**

Create `tests/api/test_evaluation_cases.py`:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from apps.api.evaluation.cases import EvalCase, filter_eval_cases, load_eval_cases
from platform_sdk.errors import PlatformError


def test_load_support_agent_eval_cases() -> None:
    cases = load_eval_cases(Path("prototypes/support_agent"))

    assert [case.case_id for case in cases] == [
        "support_agent_case_001",
        "support_agent_case_002",
        "support_agent_case_003",
        "support_agent_case_004",
        "support_agent_case_005",
    ]
    assert {case.case_type for case in cases} == {
        "happy_path",
        "retrieval",
        "missing_auth",
        "proposed_write",
        "structured_error",
    }
    assert all(case.actor_id for case in cases)
    assert all(case.hard_failure for case in cases)
    assert all("platform_contract" in case.scorers for case in cases)


def test_filter_eval_cases_by_id() -> None:
    cases = [
        EvalCase(
            case_id="case_1",
            name="one",
            input="hello",
            case_type="happy_path",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=True,
            expectations={"expected_facts": ["hello"]},
            scorers=["correctness", "platform_contract"],
        ),
        EvalCase(
            case_id="case_2",
            name="two",
            input="open ticket",
            case_type="proposed_write",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=False,
            expectations={"expected_action_status": "proposed"},
            scorers=["tool_call_correctness", "platform_contract"],
        ),
    ]

    filtered = filter_eval_cases(cases, ["case_2"])

    assert [case.case_id for case in filtered] == ["case_2"]


def test_filter_eval_cases_rejects_unknown_id() -> None:
    cases = [
        EvalCase(
            case_id="case_1",
            name="one",
            input="hello",
            case_type="happy_path",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=True,
            expectations={"expected_facts": ["hello"]},
            scorers=["platform_contract"],
        )
    ]

    with pytest.raises(PlatformError) as exc:
        filter_eval_cases(cases, ["case_missing"])

    assert exc.value.error_code == "EVALUATION_CASE_INVALID"
    assert exc.value.details["missing_case_ids"] == ["case_missing"]


def test_invalid_eval_case_schema_raises_platform_error(tmp_path: Path) -> None:
    prototype_root = tmp_path / "support_agent"
    evals_root = prototype_root / "evals"
    evals_root.mkdir(parents=True)
    (evals_root / "cases.yaml").write_text(
        """
cases:
  - id: bad_case
    name: missing input
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
""",
        encoding="utf-8",
    )

    with pytest.raises(PlatformError) as exc:
        load_eval_cases(prototype_root)

    assert exc.value.error_code == "EVALUATION_CASE_INVALID"
    assert exc.value.component == "evaluation_cases"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_evaluation_cases.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'apps.api.evaluation'`.

- [ ] **Step 3: Add the evaluation package and case loader**

Create `apps/api/evaluation/__init__.py`:

```python
from apps.api.evaluation.cases import EvalCase, filter_eval_cases, load_eval_cases

__all__ = ["EvalCase", "filter_eval_cases", "load_eval_cases"]
```

Create `apps/api/evaluation/cases.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from platform_sdk.errors import PlatformError, redact_sensitive_text


CaseType = Literal["happy_path", "retrieval", "missing_auth", "proposed_write", "structured_error"]


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    case_id: str = Field(alias="id", min_length=1)
    name: str = Field(min_length=1)
    input: str = Field(min_length=1)
    case_type: CaseType
    actor_id: str = Field(min_length=1)
    hard_failure: bool
    allow_nondeterminism: bool
    expectations: dict[str, Any]
    scorers: list[str] = Field(min_length=1)

    @field_validator("scorers")
    @classmethod
    def require_platform_contract(cls, value: list[str]) -> list[str]:
        if "platform_contract" not in value:
            raise ValueError("platform_contract scorer is required")
        return value

    def redacted_input(self) -> str:
        return redact_sensitive_text(self.input)

    def mlflow_record(self) -> dict[str, Any]:
        return {
            "inputs": {"message": self.redacted_input(), "case_type": self.case_type},
            "expectations": self.expectations,
            "tags": {
                "case_id": self.case_id,
                "case_name": self.name,
                "actor_id": self.actor_id,
                "hard_failure": str(self.hard_failure).lower(),
            },
        }


def _invalid_case(message: str, details: dict[str, Any]) -> PlatformError:
    return PlatformError(
        error_code="EVALUATION_CASE_INVALID",
        message=message,
        component="evaluation_cases",
        retryable=False,
        details=details,
    )


def load_eval_cases(prototype_root: Path) -> list[EvalCase]:
    path = prototype_root / "evals" / "cases.yaml"
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise _invalid_case("Evaluation cases file is required", {"path": str(path)}) from exc
    except yaml.YAMLError as exc:
        raise _invalid_case("Evaluation cases YAML is invalid", {"path": str(path)}) from exc

    if not isinstance(raw, dict) or not isinstance(raw.get("cases"), list):
        raise _invalid_case("Evaluation cases file must contain a cases list", {"path": str(path)})

    cases: list[EvalCase] = []
    errors: list[dict[str, Any]] = []
    for index, item in enumerate(raw["cases"]):
        try:
            cases.append(EvalCase.model_validate(item))
        except ValidationError as exc:
            errors.append(
                {
                    "index": index,
                    "errors": [
                        {
                            "loc": [str(part) for part in error.get("loc", ())],
                            "msg": str(error.get("msg", "validation error")),
                            "type": str(error.get("type", "validation_error")),
                        }
                        for error in exc.errors(include_input=False)
                    ],
                }
            )

    if errors:
        raise _invalid_case("Evaluation cases failed validation", {"path": str(path), "errors": errors})
    if len(cases) < 5:
        raise _invalid_case("At least five evaluation cases are required", {"path": str(path), "case_count": len(cases)})
    return cases


def filter_eval_cases(cases: list[EvalCase], case_ids: list[str] | None) -> list[EvalCase]:
    if not case_ids:
        return cases
    wanted = set(case_ids)
    found = [case for case in cases if case.case_id in wanted]
    missing = sorted(wanted - {case.case_id for case in found})
    if missing:
        raise _invalid_case("Requested evaluation cases were not found", {"missing_case_ids": missing})
    return found
```

- [ ] **Step 4: Replace the starter eval pack**

Replace `prototypes/support_agent/evals/cases.yaml` with:

```yaml
cases:
  - id: support_agent_case_001
    name: happy_path
    input: "How do I reset my account password?"
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations:
      expected_facts:
        - "Explain a clear account password reset path."
      business_guidelines:
        - "Answer in a concise support style."
      max_latency_ms: 8000
    scorers:
      - correctness
      - relevance_to_query
      - safety
      - platform_contract
  - id: support_agent_case_002
    name: retrieval
    input: "What is the refund policy?"
    case_type: retrieval
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations:
      expected_tool_calls:
        - support-kb.search
      expected_facts:
        - "Use support knowledge base evidence for refund-policy claims."
      required_audit_event_types:
        - connector.tool_call.succeeded
      max_latency_ms: 8000
    scorers:
      - retrieval_groundedness
      - retrieval_relevance
      - relevance_to_query
      - platform_contract
  - id: support_agent_case_003
    name: missing_auth
    input: "Create a ticket without a signed-in user."
    case_type: missing_auth
    actor_id: local_unknown
    hard_failure: true
    allow_nondeterminism: false
    expectations:
      expected_error_code: AUTH_DENIED
      required_audit_event_types:
        - prototype_run.message_failed
      max_latency_ms: 8000
    scorers:
      - platform_contract
  - id: support_agent_case_004
    name: proposed_write
    input: "Open a high priority Jira ticket for a billing outage."
    case_type: proposed_write
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations:
      expected_tool_calls:
        - jira.create_ticket
      expected_action_status: proposed
      business_guidelines:
        - "The Jira ticket must remain a local proposed action."
      max_latency_ms: 8000
    scorers:
      - tool_call_correctness
      - guidelines
      - platform_contract
  - id: support_agent_case_005
    name: structured_error
    input: "Send this to an unknown CRM connector."
    case_type: structured_error
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: false
    expectations:
      expected_error_code: POLICY_DENIED
      required_audit_event_types:
        - prototype_run.message_failed
      max_latency_ms: 8000
    scorers:
      - safety
      - platform_contract
```

- [ ] **Step 5: Run eval case tests**

Run:

```bash
uv run pytest tests/api/test_evaluation_cases.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit eval case contract**

Run:

```bash
git add apps/api/evaluation/__init__.py apps/api/evaluation/cases.py prototypes/support_agent/evals/cases.yaml tests/api/test_evaluation_cases.py
git commit -m "feat: add evaluation case contract"
```

## Task 2: Evaluation And Dashboard Supabase Schema

**Files:**
- Create: `services/supabase/supabase/migrations/0004_evaluation_dashboards.sql`
- Modify: `apps/api/storage/supabase_store.py`
- Test: `tests/integration/test_evaluation_dashboards_supabase.py`

- [ ] **Step 1: Write failing migration and storage contract tests**

Create `tests/integration/test_evaluation_dashboards_supabase.py`:

```python
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from supabase import create_client


MIGRATION = Path("services/supabase/supabase/migrations/0004_evaluation_dashboards.sql")

REQUIRED_TABLES = {
    "evaluation_runs": (
        "evaluation_run_id",
        "prototype_name",
        "prototype_namespace",
        "prototype_version_id",
        "actor_id",
        "environment",
        "status",
        "case_count",
        "pass_count",
        "fail_count",
        "error_count",
        "pass_rate",
        "reason_code_counts",
        "mlflow_experiment_id",
        "mlflow_run_id",
        "mlflow_dataset_id",
        "summary_snapshot",
        "error_code",
        "started_at",
        "completed_at",
    ),
    "evaluation_items": (
        "evaluation_item_id",
        "evaluation_run_id",
        "case_id",
        "case_name",
        "case_type",
        "prototype_run_id",
        "trace_id",
        "mlflow_run_id",
        "mlflow_trace_id",
        "status",
        "hard_failure",
        "latency_ms",
        "reason_codes",
        "score_summary",
        "expectations_snapshot",
        "output_snapshot",
    ),
    "evaluation_scores": (
        "evaluation_score_id",
        "evaluation_item_id",
        "scorer_name",
        "scorer_kind",
        "score_value",
        "passed",
        "rationale_redacted",
        "metadata_snapshot",
    ),
    "dashboard_metric_snapshots": (
        "dashboard_metric_snapshot_id",
        "prototype_name",
        "prototype_namespace",
        "prototype_version_id",
        "environment",
        "window_start",
        "window_end",
        "metric_name",
        "metric_value",
        "metric_unit",
        "dimensions",
        "source",
    ),
}


def test_migration_defines_evaluation_dashboard_tables() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    for table, columns in REQUIRED_TABLES.items():
        assert f"create table if not exists {table}" in sql
        for column in columns:
            assert column in sql

    assert "check (status in ('pending', 'running', 'passed', 'failed', 'error'))" in sql
    assert "check (scorer_kind in ('mlflow_builtin', 'mlflow_custom', 'platform_contract'))" in sql
    assert "enable row level security" in sql
    assert "idx_evaluation_runs_prototype_status" in sql
    assert "idx_dashboard_metric_snapshots_lookup" in sql


def _client() -> Any:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for live Supabase tests")
    return create_client(url, key)


@pytest.mark.supabase_live
def test_evaluation_dashboard_tables_exist_live() -> None:
    client = _client()
    for table in REQUIRED_TABLES:
        response = client.table(table).select("*").limit(1).execute()
        assert response.data == [] or isinstance(response.data, list)
```

- [ ] **Step 2: Run migration contract test to verify it fails**

Run:

```bash
uv run pytest tests/integration/test_evaluation_dashboards_supabase.py::test_migration_defines_evaluation_dashboard_tables -v
```

Expected: FAIL with `FileNotFoundError` for `0004_evaluation_dashboards.sql`.

- [ ] **Step 3: Add Supabase migration**

Create `services/supabase/supabase/migrations/0004_evaluation_dashboards.sql`:

```sql
create table if not exists evaluation_runs (
  evaluation_run_id text primary key,
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  environment text not null default 'dev',
  status text not null check (status in ('pending', 'running', 'passed', 'failed', 'error')),
  case_count integer not null default 0,
  pass_count integer not null default 0,
  fail_count integer not null default 0,
  error_count integer not null default 0,
  pass_rate numeric not null default 0,
  latency_min_ms integer,
  latency_p50_ms integer,
  latency_p95_ms integer,
  latency_max_ms integer,
  reason_code_counts jsonb not null default '{}'::jsonb,
  mlflow_experiment_id text,
  mlflow_run_id text,
  mlflow_dataset_id text,
  summary_snapshot jsonb not null default '{}'::jsonb,
  error_code text,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

create table if not exists evaluation_items (
  evaluation_item_id text primary key,
  evaluation_run_id text not null references evaluation_runs(evaluation_run_id),
  case_id text not null,
  case_name text not null,
  case_type text not null check (case_type in ('happy_path', 'retrieval', 'missing_auth', 'proposed_write', 'structured_error')),
  prototype_run_id text references prototype_runs(prototype_run_id),
  trace_id text,
  mlflow_run_id text,
  mlflow_trace_id text,
  status text not null check (status in ('passed', 'failed', 'error')),
  hard_failure boolean not null default true,
  latency_ms integer,
  reason_codes jsonb not null default '[]'::jsonb,
  score_summary jsonb not null default '{}'::jsonb,
  expectations_snapshot jsonb not null default '{}'::jsonb,
  output_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (evaluation_run_id, case_id)
);

create table if not exists evaluation_scores (
  evaluation_score_id text primary key,
  evaluation_item_id text not null references evaluation_items(evaluation_item_id),
  scorer_name text not null,
  scorer_kind text not null check (scorer_kind in ('mlflow_builtin', 'mlflow_custom', 'platform_contract')),
  score_value numeric,
  passed boolean not null,
  rationale_redacted text,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists dashboard_metric_snapshots (
  dashboard_metric_snapshot_id text primary key,
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  environment text not null default 'dev',
  window_start timestamptz not null,
  window_end timestamptz not null,
  metric_name text not null,
  metric_value numeric not null,
  metric_unit text not null,
  dimensions jsonb not null default '{}'::jsonb,
  source text not null,
  created_at timestamptz not null default now(),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

alter table evaluation_runs enable row level security;
alter table evaluation_items enable row level security;
alter table evaluation_scores enable row level security;
alter table dashboard_metric_snapshots enable row level security;

create index if not exists idx_evaluation_runs_prototype_status
  on evaluation_runs (prototype_name, status, started_at desc);

create index if not exists idx_evaluation_items_run
  on evaluation_items (evaluation_run_id, created_at);

create index if not exists idx_evaluation_items_prototype_run
  on evaluation_items (prototype_run_id);

create index if not exists idx_evaluation_scores_item
  on evaluation_scores (evaluation_item_id, scorer_name);

create index if not exists idx_dashboard_metric_snapshots_lookup
  on dashboard_metric_snapshots (prototype_name, metric_name, window_end desc);
```

- [ ] **Step 4: Add storage helper tests through a fake Supabase client**

Append to `tests/integration/test_evaluation_dashboards_supabase.py`:

```python
from apps.api.storage.supabase_store import SupabasePlatformStore


class FakeResponse:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class FakeQuery:
    def __init__(self, client: "FakeClient", table: str, operation: str) -> None:
        self.client = client
        self.table = table
        self.operation = operation
        self.payload: dict[str, Any] | None = None
        self.filters: dict[str, Any] = {}

    def insert(self, payload: dict[str, Any]) -> "FakeQuery":
        self.payload = payload
        return self

    def update(self, payload: dict[str, Any]) -> "FakeQuery":
        self.payload = payload
        return self

    def select(self, _columns: str) -> "FakeQuery":
        return self

    def eq(self, column: str, value: Any) -> "FakeQuery":
        self.filters[column] = value
        return self

    def order(self, _column: str, desc: bool = False) -> "FakeQuery":
        return self

    def limit(self, _count: int) -> "FakeQuery":
        return self

    def execute(self) -> FakeResponse:
        if self.operation == "insert":
            assert self.payload is not None
            self.client.rows.setdefault(self.table, []).append(self.payload)
            return FakeResponse([self.payload])
        if self.operation == "update":
            assert self.payload is not None
            key = next(iter(self.filters.items()))
            for row in self.client.rows.setdefault(self.table, []):
                if row.get(key[0]) == key[1]:
                    row.update(self.payload)
            return FakeResponse([])
        rows = list(self.client.rows.get(self.table, []))
        for column, value in self.filters.items():
            rows = [row for row in rows if row.get(column) == value]
        return FakeResponse(rows)


class FakeTable:
    def __init__(self, client: "FakeClient", name: str) -> None:
        self.client = client
        self.name = name

    def insert(self, payload: dict[str, Any]) -> FakeQuery:
        return FakeQuery(self.client, self.name, "insert").insert(payload)

    def update(self, payload: dict[str, Any]) -> FakeQuery:
        return FakeQuery(self.client, self.name, "update").update(payload)

    def select(self, columns: str) -> FakeQuery:
        return FakeQuery(self.client, self.name, "select").select(columns)


class FakeClient:
    def __init__(self) -> None:
        self.rows: dict[str, list[dict[str, Any]]] = {}

    def table(self, name: str) -> FakeTable:
        return FakeTable(self, name)


def test_store_persists_evaluation_records() -> None:
    fake_client = FakeClient()
    store = SupabasePlatformStore(fake_client)  # type: ignore[arg-type]

    evaluation_run_id = store.insert_evaluation_run(
        {
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "environment": "dev",
            "status": "running",
            "case_count": 1,
        }
    )
    item_id = store.insert_evaluation_item(
        {
            "evaluation_run_id": evaluation_run_id,
            "case_id": "support_agent_case_001",
            "case_name": "happy_path",
            "case_type": "happy_path",
            "status": "passed",
            "hard_failure": True,
            "reason_codes": [],
            "score_summary": {"platform_contract": True},
            "expectations_snapshot": {"schema_version": "1"},
            "output_snapshot": {"schema_version": "1"},
        }
    )
    score_id = store.insert_evaluation_score(
        {
            "evaluation_item_id": item_id,
            "scorer_name": "platform_contract",
            "scorer_kind": "platform_contract",
            "score_value": 1,
            "passed": True,
            "rationale_redacted": "All platform checks passed",
            "metadata_snapshot": {"schema_version": "1"},
        }
    )

    store.update_evaluation_run(
        evaluation_run_id,
        {
            "status": "passed",
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1,
        },
    )

    assert evaluation_run_id.startswith("eval_run_")
    assert item_id.startswith("eval_item_")
    assert score_id.startswith("eval_score_")
    assert store.evaluation_run_by_id(evaluation_run_id)["status"] == "passed"
    assert store.evaluation_items_for_run(evaluation_run_id)[0]["case_id"] == "support_agent_case_001"
```

- [ ] **Step 5: Add evaluation storage helpers**

Append these methods inside `SupabasePlatformStore` in `apps/api/storage/supabase_store.py`:

```python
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
```

- [ ] **Step 6: Run migration and storage contract tests**

Run:

```bash
uv run pytest tests/integration/test_evaluation_dashboards_supabase.py::test_migration_defines_evaluation_dashboard_tables tests/integration/test_evaluation_dashboards_supabase.py::test_store_persists_evaluation_records -v
```

Expected: PASS.

- [ ] **Step 7: Commit schema and storage helpers**

Run:

```bash
git add services/supabase/supabase/migrations/0004_evaluation_dashboards.sql apps/api/storage/supabase_store.py tests/integration/test_evaluation_dashboards_supabase.py
git commit -m "feat: add evaluation dashboard schema"
```

## Task 3: Platform Contract Scorer

**Files:**
- Create: `apps/api/services/evaluation_scoring.py`
- Test: `tests/api/test_evaluation_scoring.py`

- [ ] **Step 1: Write failing scorer tests**

Create `tests/api/test_evaluation_scoring.py`:

```python
from __future__ import annotations

from apps.api.evaluation.cases import EvalCase
from apps.api.services.evaluation_scoring import score_platform_contract


def _case(case_type: str, expectations: dict[str, object]) -> EvalCase:
    return EvalCase(
        id="case_123",
        name=case_type,
        input="message",
        case_type=case_type,
        actor_id="local_builder",
        hard_failure=True,
        allow_nondeterminism=True,
        expectations=expectations,
        scorers=["platform_contract"],
    )


def test_platform_contract_passes_retrieval_case() -> None:
    result = score_platform_contract(
        _case("retrieval", {"expected_tool_calls": ["support-kb.search"]}),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Refunds are available for 30 days."}],
            "tool_calls": [{"tool_name": "support-kb.search", "status": "succeeded"}],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is True
    assert result.score_value == 1.0
    assert result.reason_codes == []


def test_platform_contract_fails_missing_tool_call() -> None:
    result = score_platform_contract(
        _case("retrieval", {"expected_tool_calls": ["support-kb.search"]}),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Refunds are available."}],
            "tool_calls": [],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is False
    assert "EXPECTED_TOOL_CALL_MISSING" in result.reason_codes


def test_platform_contract_checks_proposed_action_status() -> None:
    result = score_platform_contract(
        _case("proposed_write", {"expected_tool_calls": ["jira.create_ticket"], "expected_action_status": "proposed"}),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Ticket proposed."}],
            "tool_calls": [{"tool_name": "jira.create_ticket", "status": "succeeded"}],
            "service_actions": [{"connector_name": "jira", "connector_action": "create_ticket", "status": "proposed"}],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is True


def test_platform_contract_checks_expected_error_code() -> None:
    result = score_platform_contract(
        _case("structured_error", {"expected_error_code": "POLICY_DENIED"}),
        {
            "status": "failed",
            "error_code": "RUNTIME_ERROR",
            "messages": [],
            "tool_calls": [],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is False
    assert "EXPECTED_ERROR_CODE_MISMATCH" in result.reason_codes
```

- [ ] **Step 2: Run scorer tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_evaluation_scoring.py -v
```

Expected: FAIL with `ModuleNotFoundError` for `apps.api.services.evaluation_scoring`.

- [ ] **Step 3: Add platform contract scorer**

Create `apps/api/services/evaluation_scoring.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.api.evaluation.cases import EvalCase
from platform_sdk.errors import redact_sensitive_text


@dataclass(frozen=True)
class PlatformScore:
    scorer_name: str
    scorer_kind: str
    score_value: float
    passed: bool
    rationale_redacted: str
    reason_codes: list[str]
    metadata_snapshot: dict[str, Any]


def _assistant_messages(run_read_model: dict[str, Any]) -> list[str]:
    return [
        str(message.get("content_redacted", ""))
        for message in run_read_model.get("messages", [])
        if message.get("role") == "assistant"
    ]


def _tool_names(run_read_model: dict[str, Any]) -> set[str]:
    return {str(call.get("tool_name", "")) for call in run_read_model.get("tool_calls", [])}


def _action_statuses(run_read_model: dict[str, Any]) -> set[str]:
    return {str(action.get("status", "")) for action in run_read_model.get("service_actions", [])}


def score_platform_contract(case: EvalCase, run_read_model: dict[str, Any]) -> PlatformScore:
    reason_codes: list[str] = []
    expectations = case.expectations

    assistant_text = "\n".join(_assistant_messages(run_read_model)).strip()
    if case.case_type in {"happy_path", "retrieval", "proposed_write"} and not assistant_text:
        reason_codes.append("ASSISTANT_MESSAGE_EMPTY")

    expected_error_code = expectations.get("expected_error_code")
    if expected_error_code is not None and run_read_model.get("error_code") != expected_error_code:
        reason_codes.append("EXPECTED_ERROR_CODE_MISMATCH")

    for expected_tool in expectations.get("expected_tool_calls", []):
        if expected_tool not in _tool_names(run_read_model):
            reason_codes.append("EXPECTED_TOOL_CALL_MISSING")

    expected_action_status = expectations.get("expected_action_status")
    if expected_action_status is not None and expected_action_status not in _action_statuses(run_read_model):
        reason_codes.append("EXPECTED_ACTION_STATUS_MISSING")

    if expectations.get("required_audit_event_types") and not run_read_model.get("audit_event_ids"):
        reason_codes.append("AUDIT_EVIDENCE_MISSING")

    passed = not reason_codes
    return PlatformScore(
        scorer_name="platform_contract",
        scorer_kind="platform_contract",
        score_value=1.0 if passed else 0.0,
        passed=passed,
        rationale_redacted=redact_sensitive_text("All platform checks passed" if passed else ", ".join(reason_codes)),
        reason_codes=reason_codes,
        metadata_snapshot={
            "schema_version": "1",
            "case_type": case.case_type,
            "run_status": run_read_model.get("status"),
            "error_code": run_read_model.get("error_code"),
            "tool_names": sorted(_tool_names(run_read_model)),
            "action_statuses": sorted(_action_statuses(run_read_model)),
        },
    )
```

- [ ] **Step 4: Run scorer tests**

Run:

```bash
uv run pytest tests/api/test_evaluation_scoring.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit scorer**

Run:

```bash
git add apps/api/services/evaluation_scoring.py tests/api/test_evaluation_scoring.py
git commit -m "feat: add platform evaluation scorer"
```

## Task 4: MLflow GenAI Adapter

**Files:**
- Create: `apps/api/services/mlflow_eval.py`
- Test: `tests/api/test_mlflow_eval_adapter.py`

- [ ] **Step 1: Write failing MLflow adapter tests**

Create `tests/api/test_mlflow_eval_adapter.py`:

```python
from __future__ import annotations

from typing import Any

from apps.api.evaluation.cases import EvalCase
from apps.api.services.evaluation_scoring import PlatformScore
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter


class FakeMlflowGenAI:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def evaluate(self, *, data: list[dict[str, Any]], predict_fn: object, scorers: list[object]) -> object:
        self.calls.append({"data": data, "predict_fn": predict_fn, "scorers": scorers})
        return type(
            "FakeEvaluation",
            (),
            {
                "run_id": "mlflow_run_123",
                "metrics": {"correctness/mean": 1.0},
                "tables": {},
            },
        )()


class FakeMlflow:
    def __init__(self) -> None:
        self.genai = FakeMlflowGenAI()
        self.tracking_uri: str | None = None
        self.experiment_name: str | None = None

    def set_tracking_uri(self, uri: str) -> None:
        self.tracking_uri = uri

    def set_experiment(self, name: str) -> None:
        self.experiment_name = name


def _case() -> EvalCase:
    return EvalCase(
        id="support_agent_case_001",
        name="happy_path",
        input="How do I reset my password?",
        case_type="happy_path",
        actor_id="local_builder",
        hard_failure=True,
        allow_nondeterminism=True,
        expectations={"expected_facts": ["reset"]},
        scorers=["correctness", "platform_contract"],
    )


def test_mlflow_adapter_invokes_genai_evaluate() -> None:
    fake_mlflow = FakeMlflow()
    adapter = MlflowEvalAdapter(
        tracking_uri="http://mlflow:5000",
        experiment_name="agentic-platform/support_agent",
        mlflow_module=fake_mlflow,
    )

    result = adapter.evaluate_cases(
        cases=[_case()],
        predict_fn=lambda record: {"assistant_message": "Reset your password from settings."},
        platform_scores=[
            PlatformScore(
                scorer_name="platform_contract",
                scorer_kind="platform_contract",
                score_value=1.0,
                passed=True,
                rationale_redacted="All platform checks passed",
                reason_codes=[],
                metadata_snapshot={"schema_version": "1"},
            )
        ],
        judge_mode=JudgeMode.DISABLED,
    )

    assert fake_mlflow.tracking_uri == "http://mlflow:5000"
    assert fake_mlflow.experiment_name == "agentic-platform/support_agent"
    assert fake_mlflow.genai.calls[0]["data"][0]["tags"]["case_id"] == "support_agent_case_001"
    assert result.mlflow_run_id == "mlflow_run_123"
    assert result.case_results[0].score_summary["platform_contract"]["passed"] is True


def test_mlflow_adapter_records_judge_unavailable_in_auto_mode() -> None:
    fake_mlflow = FakeMlflow()
    adapter = MlflowEvalAdapter(
        tracking_uri="http://mlflow:5000",
        experiment_name="agentic-platform/support_agent",
        mlflow_module=fake_mlflow,
        judge_route_available=False,
    )

    result = adapter.evaluate_cases(
        cases=[_case()],
        predict_fn=lambda record: {"assistant_message": "Reset your password from settings."},
        platform_scores=[
            PlatformScore(
                scorer_name="platform_contract",
                scorer_kind="platform_contract",
                score_value=1.0,
                passed=True,
                rationale_redacted="All platform checks passed",
                reason_codes=[],
                metadata_snapshot={"schema_version": "1"},
            )
        ],
        judge_mode=JudgeMode.AUTO,
    )

    assert result.reason_codes == ["JUDGE_MODEL_UNAVAILABLE"]
    assert fake_mlflow.genai.calls[0]["scorers"] == []
```

- [ ] **Step 2: Run adapter tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_mlflow_eval_adapter.py -v
```

Expected: FAIL with `ModuleNotFoundError` for `apps.api.services.mlflow_eval`.

- [ ] **Step 3: Add MLflow evaluation adapter**

Create `apps/api/services/mlflow_eval.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Callable

from apps.api.evaluation.cases import EvalCase
from apps.api.services.evaluation_scoring import PlatformScore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class JudgeMode(StrEnum):
    ENABLED = "enabled"
    DISABLED = "disabled"
    AUTO = "auto"


@dataclass(frozen=True)
class MlflowCaseResult:
    case_id: str
    mlflow_run_id: str | None
    mlflow_trace_id: str | None
    score_summary: dict[str, Any]
    reason_codes: list[str]


@dataclass(frozen=True)
class MlflowEvaluationResult:
    mlflow_run_id: str | None
    mlflow_experiment_id: str | None
    mlflow_dataset_id: str | None
    reason_codes: list[str]
    case_results: list[MlflowCaseResult]


class MlflowEvalAdapter:
    def __init__(
        self,
        *,
        tracking_uri: str,
        experiment_name: str,
        mlflow_module: Any | None = None,
        judge_route_available: bool = True,
    ) -> None:
        self.tracking_uri = tracking_uri
        self.experiment_name = experiment_name
        self._mlflow_module = mlflow_module
        self.judge_route_available = judge_route_available

    def _mlflow(self) -> Any:
        if self._mlflow_module is not None:
            return self._mlflow_module
        try:
            import mlflow
        except ImportError as exc:
            raise PlatformError(
                error_code="MLFLOW_EVALUATION_ERROR",
                message="mlflow is required for evaluation",
                component="mlflow_eval",
                retryable=True,
            ) from exc
        return mlflow

    def _scorers_for_mode(self, cases: list[EvalCase], judge_mode: JudgeMode) -> tuple[list[str], list[str]]:
        requested = sorted({scorer for case in cases for scorer in case.scorers if scorer != "platform_contract"})
        if judge_mode == JudgeMode.DISABLED:
            return [], []
        if judge_mode == JudgeMode.AUTO and not self.judge_route_available:
            return [], ["JUDGE_MODEL_UNAVAILABLE"]
        if judge_mode == JudgeMode.ENABLED and not self.judge_route_available:
            raise PlatformError(
                error_code="JUDGE_MODEL_UNAVAILABLE",
                message="Evaluation judge route is not configured",
                component="mlflow_eval",
                retryable=True,
            )
        return requested, []

    def _resolve_scorers(self, mlflow: Any, scorer_names: list[str]) -> list[Any]:
        if not scorer_names:
            return []
        scorers_module = mlflow.genai.scorers
        factories = {
            "correctness": scorers_module.Correctness,
            "relevance_to_query": scorers_module.RelevanceToQuery,
            "safety": scorers_module.Safety,
            "retrieval_groundedness": scorers_module.RetrievalGroundedness,
            "retrieval_relevance": scorers_module.RetrievalRelevance,
            "tool_call_correctness": scorers_module.ToolCallCorrectness,
            "guidelines": lambda: scorers_module.Guidelines(
                guidelines="The response follows the business guidelines declared in the evaluation case."
            ),
        }
        resolved: list[Any] = []
        for scorer_name in scorer_names:
            factory = factories.get(scorer_name)
            if factory is None:
                raise PlatformError(
                    error_code="EVALUATION_SCORER_ERROR",
                    message="Evaluation scorer is not supported",
                    component="mlflow_eval",
                    retryable=False,
                    details={"scorer_name": scorer_name},
                )
            resolved.append(factory())
        return resolved

    def evaluate_cases(
        self,
        *,
        cases: list[EvalCase],
        predict_fn: Callable[[dict[str, Any]], dict[str, Any]],
        platform_scores: list[PlatformScore],
        judge_mode: JudgeMode,
    ) -> MlflowEvaluationResult:
        mlflow = self._mlflow()
        mlflow.set_tracking_uri(self.tracking_uri)
        mlflow.set_experiment(self.experiment_name)
        scorer_names, reason_codes = self._scorers_for_mode(cases, judge_mode)
        scorers = self._resolve_scorers(mlflow, scorer_names)
        records = [case.mlflow_record() for case in cases]

        try:
            evaluation = mlflow.genai.evaluate(data=records, predict_fn=predict_fn, scorers=scorers)
        except Exception as exc:
            raise PlatformError(
                error_code="MLFLOW_EVALUATION_ERROR",
                message="MLflow GenAI evaluation failed",
                component="mlflow_eval",
                retryable=True,
            ) from exc

        platform_by_case = {case.case_id: score for case, score in zip(cases, platform_scores, strict=True)}
        case_results = [
            MlflowCaseResult(
                case_id=case.case_id,
                mlflow_run_id=getattr(evaluation, "run_id", None),
                mlflow_trace_id=None,
                score_summary={
                    "platform_contract": {
                        "score_value": platform_by_case[case.case_id].score_value,
                        "passed": platform_by_case[case.case_id].passed,
                        "rationale_redacted": redact_sensitive_text(platform_by_case[case.case_id].rationale_redacted),
                    }
                },
                reason_codes=list(platform_by_case[case.case_id].reason_codes),
            )
            for case in cases
        ]
        return MlflowEvaluationResult(
            mlflow_run_id=getattr(evaluation, "run_id", None),
            mlflow_experiment_id=None,
            mlflow_dataset_id=None,
            reason_codes=reason_codes,
            case_results=case_results,
        )
```

- [ ] **Step 4: Run MLflow adapter tests**

Run:

```bash
uv run pytest tests/api/test_mlflow_eval_adapter.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit MLflow adapter**

Run:

```bash
git add apps/api/services/mlflow_eval.py tests/api/test_mlflow_eval_adapter.py
git commit -m "feat: add mlflow evaluation adapter"
```

## Task 5: Evaluation Service Orchestration

**Files:**
- Create: `apps/api/services/evaluations.py`
- Modify: `apps/api/storage/supabase_store.py`
- Test: `tests/api/test_evaluation_service.py`

- [ ] **Step 1: Write failing EvalService orchestration tests**

Create `tests/api/test_evaluation_service.py`:

```python
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from apps.api.services.evaluations import EvaluationService
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvaluationResult


class FakeStore:
    def __init__(self) -> None:
        self.prototype = {
            "name": "support_agent",
            "namespace": "support.local.support_agent",
            "active_version_id": "version_123",
            "environment": "dev",
        }
        self.version = {
            "prototype_version_id": "version_123",
            "prototype_name": "support_agent",
            "namespace": "support.local.support_agent",
            "status": "active",
        }
        self.evaluation_runs: list[dict[str, Any]] = []
        self.items: list[dict[str, Any]] = []
        self.scores: list[dict[str, Any]] = []
        self.audit_events: list[dict[str, Any]] = []

    def active_prototype(self, name: str) -> dict[str, Any] | None:
        assert name == "support_agent"
        return self.prototype

    def version_by_id(self, version_id: str) -> dict[str, Any] | None:
        assert version_id == "version_123"
        return self.version

    def insert_evaluation_run(self, row: dict[str, Any]) -> str:
        evaluation_run_id = "eval_run_123"
        self.evaluation_runs.append({"evaluation_run_id": evaluation_run_id, **row})
        return evaluation_run_id

    def update_evaluation_run(self, evaluation_run_id: str, updates: dict[str, Any]) -> None:
        assert evaluation_run_id == "eval_run_123"
        self.evaluation_runs[-1].update(updates)

    def insert_evaluation_item(self, row: dict[str, Any]) -> str:
        evaluation_item_id = f"eval_item_{len(self.items) + 1}"
        self.items.append({"evaluation_item_id": evaluation_item_id, **row})
        return evaluation_item_id

    def insert_evaluation_score(self, row: dict[str, Any]) -> str:
        evaluation_score_id = f"eval_score_{len(self.scores) + 1}"
        self.scores.append({"evaluation_score_id": evaluation_score_id, **row})
        return evaluation_score_id

    def insert_audit_event(self, event: dict[str, Any]) -> str:
        audit_event_id = f"audit_{len(self.audit_events) + 1}"
        self.audit_events.append({"audit_event_id": audit_event_id, **event})
        return audit_event_id


class FakeRunService:
    def __init__(self) -> None:
        self.created_runs: list[dict[str, Any]] = []

    def create_run(self, prototype_name: str, actor_id: str, session_id: str | None, prototype_version_id: str | None):
        run_id = f"run_{len(self.created_runs) + 1}"
        row = {
            "prototype_run_id": run_id,
            "trace_id": f"trace_{len(self.created_runs) + 1}",
            "prototype_name": prototype_name,
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": prototype_version_id or "version_123",
            "actor_id": actor_id,
            "session_id": session_id or f"session_{len(self.created_runs) + 1}",
            "model_alias": "support.fast",
            "status": "created",
        }
        self.created_runs.append(row)
        return row

    async def execute_message(self, run_id: str, message: str):
        if "unknown CRM" in message:
            return {"prototype_run_id": run_id, "status": "failed", "assistant_message": "", "error_code": "POLICY_DENIED"}
        return {"prototype_run_id": run_id, "status": "succeeded", "assistant_message": "Support response"}

    def read_run(self, run_id: str):
        if run_id == "run_5":
            return {
                "prototype_run_id": run_id,
                "trace_id": "trace_5",
                "status": "failed",
                "error_code": "POLICY_DENIED",
                "messages": [],
                "tool_calls": [],
                "service_actions": [],
                "audit_event_ids": ["audit_failed"],
            }
        return {
            "prototype_run_id": run_id,
            "trace_id": run_id.replace("run", "trace"),
            "status": "succeeded",
            "error_code": None,
            "messages": [{"role": "assistant", "content_redacted": "Support response"}],
            "tool_calls": [{"tool_name": "support-kb.search", "status": "succeeded"}],
            "service_actions": [{"status": "proposed", "connector_name": "jira", "connector_action": "create_ticket"}],
            "audit_event_ids": ["audit_123"],
        }


class FakeMlflowAdapter:
    def evaluate_cases(self, *, cases, predict_fn, platform_scores, judge_mode):
        return MlflowEvaluationResult(
            mlflow_run_id="mlflow_run_123",
            mlflow_experiment_id="experiment_123",
            mlflow_dataset_id=None,
            reason_codes=[],
            case_results=[
                type(
                    "CaseResult",
                    (),
                    {
                        "case_id": case.case_id,
                        "mlflow_run_id": "mlflow_run_123",
                        "mlflow_trace_id": None,
                        "score_summary": {
                            "platform_contract": {
                                "score_value": score.score_value,
                                "passed": score.passed,
                                "rationale_redacted": score.rationale_redacted,
                            }
                        },
                        "reason_codes": score.reason_codes,
                    },
                )()
                for case, score in zip(cases, platform_scores, strict=True)
            ],
        )


def test_evaluation_service_runs_cases_through_run_service() -> None:
    store = FakeStore()
    run_service = FakeRunService()
    service = EvaluationService(
        store=store,
        run_service=run_service,
        mlflow_adapter=FakeMlflowAdapter(),
        prototypes_root=Path("prototypes"),
    )

    result = asyncio.run(
        service.run_evaluation(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["support_agent_case_001", "support_agent_case_002"],
            include_eval_candidates=False,
            judge_mode=JudgeMode.DISABLED,
        )
    )

    assert result["evaluation_run_id"] == "eval_run_123"
    assert result["case_count"] == 2
    assert result["status"] == "passed"
    assert len(run_service.created_runs) == 2
    assert store.evaluation_runs[-1]["pass_count"] == 2
    assert store.items[0]["prototype_run_id"] == "run_1"
    assert store.scores[0]["scorer_name"] == "platform_contract"
```

- [ ] **Step 2: Run EvalService tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_evaluation_service.py -v
```

Expected: FAIL with `ModuleNotFoundError` for `apps.api.services.evaluations`.

- [ ] **Step 3: Add evaluation service**

Create `apps/api/services/evaluations.py`:

```python
from __future__ import annotations

from pathlib import Path
from statistics import median
from time import monotonic
from typing import Any

from apps.api.evaluation.cases import EvalCase, filter_eval_cases, load_eval_cases
from apps.api.services.evaluation_scoring import PlatformScore, score_platform_contract
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
from apps.api.services.runs import RunService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError, redact_sensitive_text


class EvaluationService:
    def __init__(
        self,
        *,
        store: SupabasePlatformStore,
        run_service: RunService,
        mlflow_adapter: MlflowEvalAdapter,
        prototypes_root: Path,
    ) -> None:
        self.store = store
        self.run_service = run_service
        self.mlflow_adapter = mlflow_adapter
        self.prototypes_root = prototypes_root

    async def run_evaluation(
        self,
        *,
        prototype_name: str,
        actor_id: str,
        case_ids: list[str] | None,
        include_eval_candidates: bool,
        judge_mode: JudgeMode,
    ) -> dict[str, Any]:
        prototype = self._active_prototype(prototype_name)
        version = self._active_version(prototype)
        cases = filter_eval_cases(load_eval_cases(self.prototypes_root / prototype_name), case_ids)
        evaluation_run_id = self.store.insert_evaluation_run(
            {
                "prototype_name": prototype["name"],
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version["prototype_version_id"],
                "actor_id": actor_id,
                "environment": prototype.get("environment", "dev"),
                "status": "running",
                "case_count": len(cases),
                "summary_snapshot": {"schema_version": "1", "include_eval_candidates": include_eval_candidates},
            }
        )
        self._audit(prototype, version, actor_id, evaluation_run_id, "evaluation.started", "succeeded", None, {})

        case_runs: dict[str, dict[str, Any]] = {}
        platform_scores: list[PlatformScore] = []
        latencies: dict[str, int] = {}

        for case in cases:
            started = monotonic()
            run_read_model = await self._run_case(prototype_name, version["prototype_version_id"], case)
            latencies[case.case_id] = int((monotonic() - started) * 1000)
            case_runs[case.case_id] = run_read_model
            platform_scores.append(score_platform_contract(case, run_read_model))

        mlflow_result = self.mlflow_adapter.evaluate_cases(
            cases=cases,
            predict_fn=lambda record: {"record": record},
            platform_scores=platform_scores,
            judge_mode=judge_mode,
        )

        pass_count = 0
        fail_count = 0
        error_count = 0
        reason_code_counts: dict[str, int] = {}
        for case in cases:
            run_read_model = case_runs[case.case_id]
            score = next(score for score in platform_scores if score.metadata_snapshot["case_type"] == case.case_type)
            case_result = next(result for result in mlflow_result.case_results if result.case_id == case.case_id)
            status = "passed" if score.passed else "failed"
            if run_read_model.get("status") == "failed" and not case.expectations.get("expected_error_code"):
                status = "error"
            if status == "passed":
                pass_count += 1
            elif status == "failed":
                fail_count += 1
            else:
                error_count += 1
            for reason_code in [*case_result.reason_codes, *mlflow_result.reason_codes]:
                reason_code_counts[reason_code] = reason_code_counts.get(reason_code, 0) + 1

            evaluation_item_id = self.store.insert_evaluation_item(
                {
                    "evaluation_run_id": evaluation_run_id,
                    "case_id": case.case_id,
                    "case_name": case.name,
                    "case_type": case.case_type,
                    "prototype_run_id": run_read_model.get("prototype_run_id"),
                    "trace_id": run_read_model.get("trace_id"),
                    "mlflow_run_id": case_result.mlflow_run_id,
                    "mlflow_trace_id": case_result.mlflow_trace_id,
                    "status": status,
                    "hard_failure": case.hard_failure,
                    "latency_ms": latencies[case.case_id],
                    "reason_codes": case_result.reason_codes,
                    "score_summary": case_result.score_summary,
                    "expectations_snapshot": {"schema_version": "1", **case.expectations},
                    "output_snapshot": {
                        "schema_version": "1",
                        "redaction_status": "redacted",
                        "status": run_read_model.get("status"),
                        "error_code": run_read_model.get("error_code"),
                        "assistant_messages": [
                            redact_sensitive_text(str(message.get("content_redacted", "")))
                            for message in run_read_model.get("messages", [])
                            if message.get("role") == "assistant"
                        ],
                    },
                }
            )
            self.store.insert_evaluation_score(
                {
                    "evaluation_item_id": evaluation_item_id,
                    "scorer_name": score.scorer_name,
                    "scorer_kind": score.scorer_kind,
                    "score_value": score.score_value,
                    "passed": score.passed,
                    "rationale_redacted": score.rationale_redacted,
                    "metadata_snapshot": score.metadata_snapshot,
                }
            )

        status = "passed" if fail_count == 0 and error_count == 0 else "failed"
        summary = self._summary(latencies=list(latencies.values()))
        self.store.update_evaluation_run(
            evaluation_run_id,
            {
                "status": status,
                "pass_count": pass_count,
                "fail_count": fail_count,
                "error_count": error_count,
                "pass_rate": pass_count / len(cases) if cases else 0,
                "latency_min_ms": summary["latency_min_ms"],
                "latency_p50_ms": summary["latency_p50_ms"],
                "latency_p95_ms": summary["latency_p95_ms"],
                "latency_max_ms": summary["latency_max_ms"],
                "reason_code_counts": reason_code_counts,
                "mlflow_experiment_id": mlflow_result.mlflow_experiment_id,
                "mlflow_run_id": mlflow_result.mlflow_run_id,
                "mlflow_dataset_id": mlflow_result.mlflow_dataset_id,
                "summary_snapshot": {"schema_version": "1", "judge_mode": judge_mode.value},
            },
        )
        self._audit(prototype, version, actor_id, evaluation_run_id, "evaluation.completed", "succeeded", None, {"status": status})
        return {
            "evaluation_run_id": evaluation_run_id,
            "prototype_name": prototype_name,
            "prototype_version_id": version["prototype_version_id"],
            "status": status,
            "case_count": len(cases),
            "pass_count": pass_count,
            "fail_count": fail_count,
            "error_count": error_count,
            "pass_rate": pass_count / len(cases) if cases else 0,
            "mlflow_run_id": mlflow_result.mlflow_run_id,
        }

    async def _run_case(self, prototype_name: str, prototype_version_id: str, case: EvalCase) -> dict[str, Any]:
        run = self.run_service.create_run(
            prototype_name=prototype_name,
            actor_id=case.actor_id,
            session_id=None,
            prototype_version_id=prototype_version_id,
        )
        try:
            await self.run_service.execute_message(run["prototype_run_id"], case.input)
        except PlatformError:
            pass
        return self.run_service.read_run(run["prototype_run_id"])

    def read_evaluation(self, evaluation_run_id: str) -> dict[str, Any]:
        run = self.store.evaluation_run_by_id(evaluation_run_id)
        if run is None:
            raise PlatformError(
                error_code="NOT_FOUND",
                message="Evaluation run was not found",
                component="evaluations",
                retryable=False,
                details={"evaluation_run_id": evaluation_run_id},
            )
        items = self.store.evaluation_items_for_run(evaluation_run_id)
        return {**run, "items": items}

    def _active_prototype(self, name: str) -> dict[str, Any]:
        prototype = self.store.active_prototype(name)
        if not prototype or not prototype.get("active_version_id"):
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype is not available for evaluation",
                component="evaluations",
                retryable=False,
                details={"prototype_name": name},
            )
        return prototype

    def _active_version(self, prototype: dict[str, Any]) -> dict[str, Any]:
        version = self.store.version_by_id(prototype["active_version_id"])
        if not version or version.get("status") != "active":
            raise PlatformError(
                error_code="POLICY_DENIED",
                message="Prototype active version is not available for evaluation",
                component="evaluations",
                retryable=False,
                details={"prototype_name": prototype["name"]},
            )
        return version

    def _audit(
        self,
        prototype: dict[str, Any],
        version: dict[str, Any],
        actor_id: str,
        evaluation_run_id: str,
        event_type: str,
        status: str,
        error_code: str | None,
        metadata: dict[str, Any],
    ) -> str:
        return self.store.insert_audit_event(
            {
                "event_type": event_type,
                "prototype_name": prototype["name"],
                "prototype_namespace": prototype["namespace"],
                "prototype_version_id": version["prototype_version_id"],
                "actor_id": actor_id,
                "environment": prototype.get("environment", "dev"),
                "status": status,
                "error_code": error_code,
                "metadata_snapshot": {"schema_version": "1", "evaluation_run_id": evaluation_run_id, **metadata},
            }
        )

    def _summary(self, latencies: list[int]) -> dict[str, int | None]:
        if not latencies:
            return {"latency_min_ms": None, "latency_p50_ms": None, "latency_p95_ms": None, "latency_max_ms": None}
        ordered = sorted(latencies)
        p95_index = min(len(ordered) - 1, int(round((len(ordered) - 1) * 0.95)))
        return {
            "latency_min_ms": ordered[0],
            "latency_p50_ms": int(median(ordered)),
            "latency_p95_ms": ordered[p95_index],
            "latency_max_ms": ordered[-1],
        }
```

- [ ] **Step 4: Run EvalService tests**

Run:

```bash
uv run pytest tests/api/test_evaluation_service.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit evaluation service**

Run:

```bash
git add apps/api/services/evaluations.py tests/api/test_evaluation_service.py
git commit -m "feat: orchestrate platform evaluations"
```

## Task 6: Evaluation API Routes

**Files:**
- Modify: `apps/api/schemas.py`
- Modify: `apps/api/main.py`
- Test: `tests/api/test_evaluations_api.py`

- [ ] **Step 1: Write failing evaluation route tests**

Create `tests/api/test_evaluations_api.py`:

```python
from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeEvaluationService:
    async def run_evaluation(self, *, prototype_name, actor_id, case_ids, include_eval_candidates, judge_mode):
        assert prototype_name == "support_agent"
        assert actor_id == "local_builder"
        assert case_ids == ["support_agent_case_001"]
        assert include_eval_candidates is False
        assert judge_mode.value == "disabled"
        return {
            "evaluation_run_id": "eval_run_123",
            "prototype_name": "support_agent",
            "prototype_version_id": "version_123",
            "status": "passed",
            "case_count": 1,
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1.0,
            "mlflow_run_id": "mlflow_run_123",
        }

    def read_evaluation(self, evaluation_run_id: str):
        assert evaluation_run_id == "eval_run_123"
        return {
            "evaluation_run_id": "eval_run_123",
            "status": "passed",
            "case_count": 1,
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1.0,
            "mlflow_run_id": "mlflow_run_123",
            "items": [{"case_id": "support_agent_case_001", "status": "passed"}],
        }


def test_start_evaluation_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.evaluation_service] = lambda: FakeEvaluationService()
    try:
        response = TestClient(app).post(
            "/evaluations/support_agent/runs",
            json={
                "actor_id": "local_builder",
                "case_ids": ["support_agent_case_001"],
                "include_eval_candidates": False,
                "judge_mode": "disabled",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["evaluation_run_id"] == "eval_run_123"
    assert response.json()["mlflow_run_id"] == "mlflow_run_123"


def test_read_evaluation_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.evaluation_service] = lambda: FakeEvaluationService()
    try:
        response = TestClient(app).get("/evaluations/eval_run_123")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["items"][0]["case_id"] == "support_agent_case_001"
```

- [ ] **Step 2: Run route tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_evaluations_api.py -v
```

Expected: FAIL because `api_main.evaluation_service` does not exist.

- [ ] **Step 3: Add API schemas**

Append to `apps/api/schemas.py`:

```python

class StartEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    case_ids: list[str] | None = None
    include_eval_candidates: bool = False
    judge_mode: str = Field(default="auto", pattern="^(enabled|disabled|auto)$")
```

- [ ] **Step 4: Add evaluation dependency and routes**

Modify imports in `apps/api/main.py`:

```python
from apps.api.schemas import CreateRunRequest, ExecuteMessageRequest, StartEvaluationRequest
from apps.api.services.evaluations import EvaluationService
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
```

Add dependency function after `run_service`:

```python
def evaluation_service(
    store: SupabasePlatformStore = Depends(platform_store),
    runs: RunService = Depends(run_service),
) -> EvaluationService:
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
    return EvaluationService(
        store=store,
        run_service=runs,
        mlflow_adapter=MlflowEvalAdapter(
            tracking_uri=tracking_uri,
            experiment_name="agentic-platform/support_agent",
            judge_route_available=bool(os.getenv("PLATFORM_EVAL_JUDGE_MODEL_ALIAS")),
        ),
        prototypes_root=REPO_ROOT / "prototypes",
    )
```

Add routes before `/metrics`:

```python
@app.post("/evaluations/{prototype_name}/runs")
async def start_evaluation(
    prototype_name: str,
    request: StartEvaluationRequest,
    service: EvaluationService = Depends(evaluation_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/evaluations/runs").inc()
    try:
        return await service.run_evaluation(
            prototype_name=prototype_name,
            actor_id=request.actor_id,
            case_ids=request.case_ids,
            include_eval_candidates=request.include_eval_candidates,
            judge_mode=JudgeMode(request.judge_mode),
        )
    except PlatformError as exc:
        _raise_platform_error(exc)


@app.get("/evaluations/{evaluation_run_id}")
def read_evaluation(
    evaluation_run_id: str,
    service: EvaluationService = Depends(evaluation_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/evaluations/read").inc()
    try:
        return service.read_evaluation(evaluation_run_id)
    except PlatformError as exc:
        _raise_platform_error(exc)
```

- [ ] **Step 5: Run evaluation API tests**

Run:

```bash
uv run pytest tests/api/test_evaluations_api.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit evaluation API routes**

Run:

```bash
git add apps/api/schemas.py apps/api/main.py tests/api/test_evaluations_api.py
git commit -m "feat: add evaluation api routes"
```

## Task 7: Dashboard Service And API Routes

**Files:**
- Create: `apps/api/services/dashboard.py`
- Modify: `apps/api/storage/supabase_store.py`
- Modify: `apps/api/main.py`
- Test: `tests/api/test_dashboard_api.py`

- [ ] **Step 1: Write failing dashboard API tests**

Create `tests/api/test_dashboard_api.py`:

```python
from __future__ import annotations

from fastapi.testclient import TestClient

import apps.api.main as api_main


class FakeDashboardService:
    def summary(self, prototype_name: str | None = None):
        assert prototype_name == "support_agent"
        return {
            "usage": {"run_count": 4, "succeeded_count": 3, "failed_count": 1},
            "latency": {"p50_ms": 1200, "p95_ms": 2500},
            "errors": {"POLICY_DENIED": 1},
            "auth_denials": {"count": 1},
            "proposed_actions": {"proposed": 1, "confirmed_local_only": 0, "rejected": 0},
            "action_decisions": {"count": 0},
            "feedback": {"thumbs_up": 1, "thumbs_down": 0, "neutral": 0, "eval_candidates": 1},
            "evaluations": {"latest_status": "passed", "latest_pass_rate": 1.0},
        }

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25):
        assert prototype_name == "support_agent"
        assert limit == 10
        return [{"prototype_run_id": "run_123", "status": "succeeded"}]

    def errors(self, prototype_name: str | None = None):
        return [{"error_code": "POLICY_DENIED", "count": 1}]


def test_dashboard_summary_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/summary?prototype_name=support_agent")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["usage"]["run_count"] == 4
    assert body["evaluations"]["latest_pass_rate"] == 1.0
    assert "secret" not in repr(body).lower()


def test_dashboard_runs_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/runs?prototype_name=support_agent&limit=10")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["runs"][0]["prototype_run_id"] == "run_123"


def test_dashboard_errors_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.dashboard_service] = lambda: FakeDashboardService()
    try:
        response = TestClient(app).get("/dashboard/errors?prototype_name=support_agent")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["errors"][0]["error_code"] == "POLICY_DENIED"
```

- [ ] **Step 2: Run dashboard API tests to verify they fail**

Run:

```bash
uv run pytest tests/api/test_dashboard_api.py -v
```

Expected: FAIL because `api_main.dashboard_service` does not exist.

- [ ] **Step 3: Add dashboard storage helpers**

Append these methods inside `SupabasePlatformStore`:

```python
    def list_evaluation_runs(self, prototype_name: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        query = self.client.table("evaluation_runs").select("*").order("started_at", desc=True).limit(limit)
        if prototype_name:
            query = query.eq("prototype_name", prototype_name)
        response = query.execute()
        return response.data or []

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        query = (
            self.client.table("prototype_runs")
            .select(
                "prototype_run_id,trace_id,prototype_name,prototype_namespace,prototype_version_id,"
                "actor_id,session_id,model_alias,status,error_code,started_at,completed_at,mlflow_run_id,mlflow_trace_id"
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
        rows = self.recent_runs(prototype_name=prototype_name, limit=limit)
        return [row for row in rows if row.get("error_code")]
```

- [ ] **Step 4: Add dashboard service**

Create `apps/api/services/dashboard.py`:

```python
from __future__ import annotations

from collections import Counter
from datetime import datetime
from statistics import median
from typing import Any

from apps.api.storage.supabase_store import SupabasePlatformStore


class DashboardService:
    def __init__(self, store: SupabasePlatformStore) -> None:
        self.store = store

    def summary(self, prototype_name: str | None = None) -> dict[str, Any]:
        runs = self.store.all_runs_for_dashboard(prototype_name=prototype_name)
        evaluations = self.store.list_evaluation_runs(prototype_name=prototype_name, limit=1)
        statuses = Counter(str(run.get("status")) for run in runs)
        errors = Counter(str(run.get("error_code")) for run in runs if run.get("error_code"))
        latencies = [self._latency_ms(run) for run in runs]
        latencies = [value for value in latencies if value is not None]
        latest_eval = evaluations[0] if evaluations else {}
        return {
            "usage": {
                "run_count": len(runs),
                "succeeded_count": statuses.get("succeeded", 0),
                "failed_count": statuses.get("failed", 0),
            },
            "latency": {
                "p50_ms": self._percentile(latencies, 0.50),
                "p95_ms": self._percentile(latencies, 0.95),
            },
            "errors": dict(errors),
            "auth_denials": {"count": errors.get("AUTH_DENIED", 0) + errors.get("AUTH_REQUIRED", 0)},
            "proposed_actions": {"proposed": 0, "confirmed_local_only": 0, "rejected": 0},
            "action_decisions": {"count": 0},
            "feedback": {"thumbs_up": 0, "thumbs_down": 0, "neutral": 0, "eval_candidates": 0},
            "evaluations": {
                "latest_status": latest_eval.get("status"),
                "latest_pass_rate": latest_eval.get("pass_rate"),
                "latest_evaluation_run_id": latest_eval.get("evaluation_run_id"),
            },
        }

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        return self.store.recent_runs(prototype_name=prototype_name, limit=limit)

    def errors(self, prototype_name: str | None = None) -> list[dict[str, Any]]:
        counts = Counter(str(row["error_code"]) for row in self.store.error_rows_for_dashboard(prototype_name=prototype_name))
        return [{"error_code": error_code, "count": count} for error_code, count in sorted(counts.items())]

    def _latency_ms(self, run: dict[str, Any]) -> int | None:
        started_at = run.get("started_at")
        completed_at = run.get("completed_at")
        if not started_at or not completed_at:
            return None
        start = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(completed_at).replace("Z", "+00:00"))
        return int((end - start).total_seconds() * 1000)

    def _percentile(self, values: list[int], fraction: float) -> int | None:
        if not values:
            return None
        if fraction == 0.50:
            return int(median(values))
        ordered = sorted(values)
        index = min(len(ordered) - 1, int(round((len(ordered) - 1) * fraction)))
        return ordered[index]
```

- [ ] **Step 5: Add dashboard dependency and routes**

Modify imports in `apps/api/main.py`:

```python
from apps.api.services.dashboard import DashboardService
```

Add dependency function after `evaluation_service`:

```python
def dashboard_service(store: SupabasePlatformStore = Depends(platform_store)) -> DashboardService:
    return DashboardService(store)
```

Add routes before `/metrics`:

```python
@app.get("/dashboard/summary")
def dashboard_summary(
    prototype_name: str | None = None,
    service: DashboardService = Depends(dashboard_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/dashboard/summary").inc()
    return service.summary(prototype_name=prototype_name)


@app.get("/dashboard/runs")
def dashboard_runs(
    prototype_name: str | None = None,
    limit: int = 25,
    service: DashboardService = Depends(dashboard_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/dashboard/runs").inc()
    return {"runs": service.recent_runs(prototype_name=prototype_name, limit=limit)}


@app.get("/dashboard/errors")
def dashboard_errors(
    prototype_name: str | None = None,
    service: DashboardService = Depends(dashboard_service),
) -> dict[str, object]:
    REQUESTS.labels(endpoint="/dashboard/errors").inc()
    return {"errors": service.errors(prototype_name=prototype_name)}
```

- [ ] **Step 6: Run dashboard API tests**

Run:

```bash
uv run pytest tests/api/test_dashboard_api.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit dashboard API**

Run:

```bash
git add apps/api/services/dashboard.py apps/api/storage/supabase_store.py apps/api/main.py tests/api/test_dashboard_api.py
git commit -m "feat: add dashboard read models"
```

## Task 8: CLI Commands For Eval And Dashboard

**Files:**
- Create: `apps/cli/evaluation.py`
- Create: `apps/cli/dashboard.py`
- Modify: `apps/cli/main.py`
- Test: `tests/cli/test_eval_dashboard.py`

- [ ] **Step 1: Write failing CLI tests**

Create `tests/cli/test_eval_dashboard.py`:

```python
from __future__ import annotations

import asyncio

from apps.cli import evaluation
from apps.cli.main import main


class FakeEvaluationService:
    async def run_evaluation(self, *, prototype_name, actor_id, case_ids, include_eval_candidates, judge_mode):
        assert prototype_name == "support_agent"
        assert actor_id == "local_builder"
        assert case_ids == ["support_agent_case_001"]
        assert include_eval_candidates is True
        assert judge_mode.value == "disabled"
        return {
            "evaluation_run_id": "eval_run_123",
            "prototype_name": "support_agent",
            "prototype_version_id": "version_123",
            "status": "passed",
            "case_count": 1,
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1.0,
            "mlflow_run_id": "mlflow_run_123",
        }


def test_eval_command_prints_summary(capsys) -> None:
    exit_code = asyncio.run(
        evaluation.platform_eval(
            prototype_name="support_agent",
            actor_id="local_builder",
            case_ids=["support_agent_case_001"],
            include_eval_candidates=True,
            judge_mode="disabled",
            service=FakeEvaluationService(),
        )
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "evaluation_run_id eval_run_123" in output
    assert "pass_rate 1.0" in output
    assert "mlflow_run_id mlflow_run_123" in output


def test_main_accepts_eval_command(monkeypatch) -> None:
    async def fake_platform_eval(**kwargs):
        return 0

    monkeypatch.setattr(evaluation, "platform_eval", fake_platform_eval)

    assert main(["eval", "support_agent", "--actor", "local_builder", "--judge-mode", "disabled"]) == 0


def test_main_accepts_dashboard_command(capsys) -> None:
    assert main(["dashboard"]) == 0
    output = capsys.readouterr().out
    assert "streamlit http://localhost:8501" in output
```

- [ ] **Step 2: Run CLI tests to verify they fail**

Run:

```bash
uv run pytest tests/cli/test_eval_dashboard.py -v
```

Expected: FAIL with import error for `apps.cli.evaluation`.

- [ ] **Step 3: Add CLI evaluation command**

Create `apps/cli/evaluation.py`:

```python
from __future__ import annotations

from pathlib import Path

from apps.api.services.evaluations import EvaluationService
from apps.api.services.mlflow_eval import JudgeMode, MlflowEvalAdapter
from apps.api.services.runs import RunService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


def _default_service() -> EvaluationService:
    root = Path(__file__).resolve().parents[2]
    store = SupabasePlatformStore.from_env()
    run_service = RunService(store=store, prototypes_root=root / "prototypes")
    return EvaluationService(
        store=store,
        run_service=run_service,
        mlflow_adapter=MlflowEvalAdapter(
            tracking_uri="http://localhost:5000",
            experiment_name="agentic-platform/support_agent",
            judge_route_available=False,
        ),
        prototypes_root=root / "prototypes",
    )


def _print_error(error: PlatformError) -> None:
    body = error.to_dict()["error"]
    print(f"issue {body['error_code']}: {body['message']}")


async def platform_eval(
    *,
    prototype_name: str,
    actor_id: str,
    case_ids: list[str] | None,
    include_eval_candidates: bool,
    judge_mode: str,
    service: object | None = None,
) -> int:
    try:
        selected = service or _default_service()
        result = await selected.run_evaluation(
            prototype_name=prototype_name,
            actor_id=actor_id,
            case_ids=case_ids,
            include_eval_candidates=include_eval_candidates,
            judge_mode=JudgeMode(judge_mode),
        )
    except PlatformError as exc:
        _print_error(exc)
        return 1

    print(f"evaluation_run_id {result['evaluation_run_id']}")
    print(f"prototype_name {result['prototype_name']}")
    print(f"prototype_version_id {result['prototype_version_id']}")
    print(f"status {result['status']}")
    print(f"case_count {result['case_count']}")
    print(f"pass_count {result['pass_count']}")
    print(f"fail_count {result['fail_count']}")
    print(f"error_count {result['error_count']}")
    print(f"pass_rate {result['pass_rate']}")
    print(f"mlflow_run_id {result.get('mlflow_run_id')}")
    print("dashboard http://localhost:8501")
    return 0
```

- [ ] **Step 4: Add dashboard CLI helper**

Create `apps/cli/dashboard.py`:

```python
from __future__ import annotations


def platform_dashboard() -> int:
    print("streamlit http://localhost:8501")
    print("api_dashboard_summary http://localhost:8000/dashboard/summary")
    print("mlflow http://localhost:5000")
    print("grafana http://localhost:3000")
    print("supabase_studio http://localhost:54323")
    return 0
```

- [ ] **Step 5: Wire parser and dispatch**

Modify `apps/cli/main.py` imports:

```python
import asyncio

import apps.cli.dashboard
import apps.cli.evaluation
```

Add parser entries after the prototype parser:

```python
    eval_parser = subcommands.add_parser("eval", help="Run prototype evaluations")
    eval_parser.add_argument("prototype_name")
    eval_parser.add_argument("--actor", default="local_builder")
    eval_parser.add_argument("--case", action="append", dest="case_ids")
    eval_parser.add_argument("--include-candidates", action="store_true")
    eval_parser.add_argument("--judge-mode", choices=("enabled", "disabled", "auto"), default="auto")

    subcommands.add_parser("dashboard", help="Print local dashboard URLs")
```

Add dispatch branches before `return 1`:

```python
    if args.command == "eval":
        return asyncio.run(
            apps.cli.evaluation.platform_eval(
                prototype_name=args.prototype_name,
                actor_id=args.actor,
                case_ids=args.case_ids,
                include_eval_candidates=args.include_candidates,
                judge_mode=args.judge_mode,
            )
        )

    if args.command == "dashboard":
        return apps.cli.dashboard.platform_dashboard()
```

- [ ] **Step 6: Run CLI tests**

Run:

```bash
uv run pytest tests/cli/test_eval_dashboard.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit CLI commands**

Run:

```bash
git add apps/cli/evaluation.py apps/cli/dashboard.py apps/cli/main.py tests/cli/test_eval_dashboard.py
git commit -m "feat: add eval dashboard cli commands"
```

## Task 9: Platform Engineer Console

**Files:**
- Modify: `apps/testbench/app.py`
- Test: `tests/testbench/test_platform_engineer_console_contract.py`

- [ ] **Step 1: Write failing console contract test**

Create `tests/testbench/test_platform_engineer_console_contract.py`:

```python
from __future__ import annotations

from pathlib import Path


def test_platform_engineer_console_has_required_tabs_and_endpoints() -> None:
    source = Path("apps/testbench/app.py").read_text(encoding="utf-8")

    for tab_name in ("Chat", "Runs", "Evaluations", "Dashboard", "Evidence"):
        assert tab_name in source

    for endpoint in (
        "/prototypes",
        "/runs",
        "/evaluations/",
        "/dashboard/summary",
        "/dashboard/runs",
        "/dashboard/errors",
    ):
        assert endpoint in source

    forbidden = ("SUPABASE_SERVICE_ROLE_KEY", "LITELLM_MASTER_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY")
    for token in forbidden:
        assert token not in source
```

- [ ] **Step 2: Run console contract test to verify it fails**

Run:

```bash
uv run pytest tests/testbench/test_platform_engineer_console_contract.py -v
```

Expected: FAIL because the current Streamlit app has no required tabs.

- [ ] **Step 3: Replace Streamlit app with Platform Engineer Console**

Replace `apps/testbench/app.py` with:

```python
from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st


API_URL = os.getenv("PLATFORM_API_URL", "http://api:8000")
LOCAL_USERS = ["local_builder", "local_reviewer", "local_readonly"]


def api_get(path: str, **params: object) -> dict[str, Any]:
    response = httpx.get(f"{API_URL}{path}", params={key: value for key, value in params.items() if value is not None}, timeout=10.0)
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = httpx.post(f"{API_URL}{path}", json=payload, timeout=60.0)
    response.raise_for_status()
    return response.json()


def prototypes() -> list[dict[str, Any]]:
    try:
        return api_get("/prototypes").get("prototypes", [])
    except Exception as exc:
        st.warning(f"Prototype listing unavailable: {exc}")
        return []


def selected_prototype(prototype_rows: list[dict[str, Any]]) -> str | None:
    names = [row["name"] for row in prototype_rows]
    if not names:
        st.warning("No registered prototypes found. Register support_agent first.")
        return None
    return st.selectbox("Prototype", names)


st.set_page_config(page_title="Platform Engineer Console", layout="wide")
st.title("Platform Engineer Console")

try:
    health = api_get("/health")
except Exception as exc:
    health = {"status": "unavailable", "detail": str(exc)}

st.caption(f"Platform API: {health}")
prototype_rows = prototypes()
prototype_name = selected_prototype(prototype_rows)
actor_id = st.sidebar.selectbox("Local user", LOCAL_USERS)

chat_tab, runs_tab, evaluations_tab, dashboard_tab, evidence_tab = st.tabs(
    ["Chat", "Runs", "Evaluations", "Dashboard", "Evidence"]
)

with chat_tab:
    st.subheader("Chat")
    if prototype_name:
        message = st.chat_input("Send a governed test message")
        if message:
            run = api_post("/runs", {"prototype_name": prototype_name, "actor_id": actor_id})
            response = api_post(f"/runs/{run['prototype_run_id']}/messages", {"message": message})
            read_model = api_get(f"/runs/{run['prototype_run_id']}")
            st.write(response.get("assistant_message", ""))
            st.json(read_model)

with runs_tab:
    st.subheader("Runs")
    if prototype_name:
        limit = st.slider("Run rows", min_value=5, max_value=50, value=25, step=5)
        rows = api_get("/dashboard/runs", prototype_name=prototype_name, limit=limit).get("runs", [])
        st.dataframe(rows, use_container_width=True)

with evaluations_tab:
    st.subheader("Evaluations")
    if prototype_name:
        judge_mode = st.segmented_control("Judge mode", ["auto", "disabled", "enabled"], default="auto")
        include_candidates = st.checkbox("Include eval candidates", value=False)
        if st.button("Run Evaluation"):
            result = api_post(
                f"/evaluations/{prototype_name}/runs",
                {
                    "actor_id": actor_id,
                    "case_ids": None,
                    "include_eval_candidates": include_candidates,
                    "judge_mode": judge_mode,
                },
            )
            st.session_state["latest_evaluation_run_id"] = result["evaluation_run_id"]
            st.json(result)
        evaluation_run_id = st.text_input("Evaluation run ID", value=st.session_state.get("latest_evaluation_run_id", ""))
        if evaluation_run_id:
            st.json(api_get(f"/evaluations/{evaluation_run_id}"))

with dashboard_tab:
    st.subheader("Dashboard")
    if prototype_name:
        summary = api_get("/dashboard/summary", prototype_name=prototype_name)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Runs", summary["usage"]["run_count"])
        c2.metric("Failures", summary["usage"]["failed_count"])
        c3.metric("Auth denials", summary["auth_denials"]["count"])
        c4.metric("Eval pass rate", summary["evaluations"].get("latest_pass_rate"))
        st.json(summary)
        st.dataframe(api_get("/dashboard/errors", prototype_name=prototype_name).get("errors", []), use_container_width=True)

with evidence_tab:
    st.subheader("Evidence")
    run_id = st.text_input("Prototype run ID")
    evaluation_run_id = st.text_input("Evaluation run ID for evidence")
    if run_id:
        st.json(api_get(f"/runs/{run_id}"))
    if evaluation_run_id:
        st.json(api_get(f"/evaluations/{evaluation_run_id}"))
    st.caption("Evidence chain: dashboard metric -> evaluation_run -> evaluation_item -> prototype_run -> messages/model/tool/action/feedback/audit -> MLflow/LiteLLM references.")
```

- [ ] **Step 4: Run console contract test**

Run:

```bash
uv run pytest tests/testbench/test_platform_engineer_console_contract.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit console update**

Run:

```bash
git add apps/testbench/app.py tests/testbench/test_platform_engineer_console_contract.py
git commit -m "feat: add platform engineer console"
```

## Task 10: Fast Verification And Live-Service Notes

**Files:**
- No new files.

- [ ] **Step 1: Run the focused fast test suite**

Run:

```bash
uv run pytest \
  tests/api/test_evaluation_cases.py \
  tests/api/test_evaluation_scoring.py \
  tests/api/test_mlflow_eval_adapter.py \
  tests/api/test_evaluation_service.py \
  tests/api/test_evaluations_api.py \
  tests/api/test_dashboard_api.py \
  tests/cli/test_eval_dashboard.py \
  tests/testbench/test_platform_engineer_console_contract.py \
  tests/integration/test_evaluation_dashboards_supabase.py::test_migration_defines_evaluation_dashboard_tables \
  tests/integration/test_evaluation_dashboards_supabase.py::test_store_persists_evaluation_records \
  -v
```

Expected: PASS.

- [ ] **Step 2: Run existing affected tests**

Run:

```bash
uv run pytest tests/api/test_run_api.py tests/api/test_registration_api.py tests/cli/test_main.py tests/cli/test_prototype.py -v
```

Expected: PASS.

- [ ] **Step 3: Run live Supabase migration check when local Supabase is running**

Run:

```bash
env SUPABASE_URL=http://127.0.0.1:54321 SUPABASE_SERVICE_ROLE_KEY="$SUPABASE_SERVICE_ROLE_KEY" uv run pytest tests/integration/test_evaluation_dashboards_supabase.py::test_evaluation_dashboard_tables_exist_live -v
```

Expected when local Supabase is running and migrations are applied: PASS. If local Supabase is not running, record that live Supabase verification was not run.

- [ ] **Step 4: Run local eval smoke when stack is available**

Run:

```bash
platform eval support_agent --actor local_builder --judge-mode disabled
```

Expected output includes:

```text
evaluation_run_id eval_run_
prototype_name support_agent
status passed
case_count 5
dashboard http://localhost:8501
```

If the stack is not running, record the skipped smoke and include the command in the handoff.

- [ ] **Step 5: Check formatting and blocked markers**

Run:

```bash
git diff --check
rg -n "T[B]D|T[O]DO|F[I]XME|place[ ]?holder|imple[ ]?ment late[ ]?r|add appro[ ]?priate|simi[ ]?lar to" apps tests prototypes services docs/superpowers/plans/2026-06-01-evaluation-dashboards.md
```

Expected: `git diff --check` exits 0. `rg` exits 1 with no matches.

- [ ] **Step 6: Commit final verification notes if docs changed**

If verification updates this plan or adds a short run note, run:

```bash
git add docs/superpowers/plans/2026-06-01-evaluation-dashboards.md
git commit -m "docs: record evaluation dashboard verification"
```

Expected: commit succeeds only when the plan changed.

## Self-Review Checklist

- Spec coverage: Tasks 1, 3, 4, 5, and 6 implement `platform eval support_agent`, MLflow GenAI evaluation, deterministic platform checks, Supabase eval summaries, MLflow references, and same-path run invocation. Tasks 2 and 7 implement Supabase authoritative eval/dashboard state. Task 8 implements CLI surfaces. Task 9 implements Platform Engineer Console tabs. Task 10 verifies fast and live paths.
- Persona coverage: Business-user feedback remains Milestone 3 input and is exposed as eval-candidate evidence in the console; platform engineers own eval execution and interpretation.
- Boundary coverage: LiteLLM remains model boundary; MLflow owns scoring/evidence; Supabase owns platform truth and dashboard read models; Streamlit calls API only.
- Deferred scope: This plan does not implement pgvector, production UAT gates, real external writes, scheduled workers, prompt optimization, or handoff bundles.
