# Production Storage Wiring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire the live Supabase project to the platform adapter by fixing the insert/upsert bug, enabling RLS on all 11 tables, and verifying correctness with live integration tests.

**Architecture:** `SupabasePlatformStore` inherits `InMemoryPlatformStore` and overrides each storage method to additionally persist to Supabase. Five of those overrides call `_insert` when the row already exists — patching them to call a new `_upsert` method (backed by `INSERT … ON CONFLICT DO UPDATE`) is the core fix. RLS is applied as a one-time SQL migration via the Supabase MCP so that only the `service_role` key can read or write rows.

**Tech Stack:** Python 3.9+, `supabase-py ≥ 2.4`, `unittest`, Supabase MCP (`project_id: wuzdcwelhtfubkpjaogc`)

---

## File Structure

| File | Action | Responsibility |
|---|---|---|
| `platform/agentic_platform/storage/supabase_store.py` | Modify | Add `_upsert` method; patch 5 update methods |
| `tests/integration/test_supabase_mlflow_adapters.py` | Modify | Extend fake client with `.upsert()` support; add unit tests for upsert paths |
| `infra/migrations/001_enable_rls.sql` | Create | RLS `ALTER TABLE` statements for all 11 tables |
| `.env` | Create | Runtime credentials (already gitignored, never committed) |
| `tests/integration/test_supabase_live.py` | Create | Live integration tests against real Supabase |

---

### Task 1: Extend the fake Supabase client and write failing unit tests for the upsert paths

**Files:**
- Modify: `tests/integration/test_supabase_mlflow_adapters.py`

The fake client (`_FakeSupabaseTable`) only implements `.insert()`. We need it to also implement `.upsert()` so we can test that the right operation is called, and so the existing test keeps passing after we fix `supabase_store.py`. We also need `_FakeSupabaseClient` to expose `op_log` so tests can assert which operation was used per table.

- [ ] **Step 1: Write failing tests for the five upsert paths**

Open `tests/integration/test_supabase_mlflow_adapters.py`. After the existing `_FakeSupabaseClient` class and before `SupabaseMlflowAdapterTests`, add the new test class. The tests will fail because `_FakeSupabaseTable` has no `.upsert()` method yet — Python will raise `AttributeError`.

Replace the current content of the file with:

```python
import unittest

from agentic_platform.contracts.enums import Environment, ProcessingState, ReviewStatus, RiskLevel, WriteActionState
from agentic_platform.observability.mlflow_adapter import NoOpTraceRecorder
from agentic_platform.storage.models import OutputEvidenceLink
from agentic_platform.storage.supabase_store import SupabasePlatformStore


class _FakeSupabaseResult:
    def __init__(self, data=None) -> None:
        self.data = data or []


class _FakeSupabaseTable:
    def __init__(self, table_name, sink, op_log) -> None:
        self.table_name = table_name
        self.sink = sink
        self.op_log = op_log
        self.payload = None

    def insert(self, payload):
        self.payload = payload
        self.op_log.setdefault(self.table_name, []).append("insert")
        return self

    def upsert(self, payload):
        self.payload = payload
        self.op_log.setdefault(self.table_name, []).append("upsert")
        return self

    def execute(self):
        self.sink.setdefault(self.table_name, []).append(self.payload)
        return _FakeSupabaseResult([self.payload])


class _FakeSupabaseClient:
    def __init__(self) -> None:
        self.sink = {}
        self.op_log = {}

    def table(self, table_name):
        return _FakeSupabaseTable(table_name, self.sink, self.op_log)


class SupabaseUpsertPathTests(unittest.TestCase):
    def _make_store_and_run(self):
        client = _FakeSupabaseClient()
        store = SupabasePlatformStore(client=client)
        run = store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="user_1",
            business_owner="owner_1",
            technical_owner="tech_1",
        )
        return client, store, run

    def test_update_processing_state_uses_upsert(self):
        client, store, run = self._make_store_and_run()
        store.update_processing_state(run.workflow_run_id, "user_1", ProcessingState.TEXT_EXTRACTED)
        self.assertIn("upsert", client.op_log.get("workflow_runs", []))

    def test_update_review_status_uses_upsert_for_workflow_run(self):
        client, store, run = self._make_store_and_run()
        store.update_review_status(run.workflow_run_id, "reviewer_1", ReviewStatus.APPROVED)
        self.assertIn("upsert", client.op_log.get("workflow_runs", []))

    def test_comment_on_review_uses_upsert_for_workflow_run(self):
        client, store, run = self._make_store_and_run()
        store.comment_on_review(run.workflow_run_id, "reviewer_1", "Looks fine")
        self.assertIn("upsert", client.op_log.get("workflow_runs", []))

    def test_mark_evaluation_candidate_uses_upsert_for_workflow_run(self):
        client, store, run = self._make_store_and_run()
        store.mark_evaluation_candidate(run.workflow_run_id, "reviewer_1", "output_001")
        self.assertIn("upsert", client.op_log.get("workflow_runs", []))

    def test_transition_write_action_uses_upsert(self):
        client, store, run = self._make_store_and_run()
        wa = store.create_write_action(
            workflow_run_id=run.workflow_run_id,
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            tool_namespace="fund_ops.investor_onboarding.crm_write",
            target_system="crm",
            payload_reference="s3://bucket/payload.json",
            expected_effect="update_crm_record",
            proposer_actor_id="user_1",
        )
        store.transition_write_action(
            write_action_id=wa.write_action_id,
            actor_id="reviewer_1",
            next_state=WriteActionState.CONFIRMATION_REQUIRED,
        )
        self.assertIn("upsert", client.op_log.get("write_action_records", []))

    def test_review_records_and_evaluation_candidates_still_use_insert(self):
        """review_records and evaluation_candidates are always new rows — must NOT use upsert."""
        client, store, run = self._make_store_and_run()
        store.update_review_status(run.workflow_run_id, "reviewer_1", ReviewStatus.APPROVED)
        store.mark_evaluation_candidate(run.workflow_run_id, "reviewer_1", "output_001")
        # Only inserts allowed for these append-only tables
        self.assertNotIn("upsert", client.op_log.get("review_records", []))
        self.assertNotIn("upsert", client.op_log.get("evaluation_candidates", []))


class SupabaseMlflowAdapterTests(unittest.TestCase):
    def test_supabase_store_persists_core_records(self) -> None:
        client = _FakeSupabaseClient()
        store = SupabasePlatformStore(client=client)
        run = store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="user_1",
            business_owner="owner_1",
            technical_owner="tech_1",
            snapshots={"profile": {"version": "v1"}},
        )

        store.record_evidence_link(
            OutputEvidenceLink(
                output_id="output_1",
                workflow_run_id=run.workflow_run_id,
                section="summary",
                item_id="summary",
                chunk_id="chunk_1",
            )
        )

        store.emit_audit(
            domain_action="model.called",
            actor_id="user_1",
            environment=Environment.DEV,
            app_namespace=run.app_namespace,
            asset_namespace="fund_ops.investor_onboarding.claude_route",
            workflow_run_id=run.workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"model_call_id": "model_call_1"},
        )

        self.assertIn("workflow_runs", client.sink)
        self.assertIn("output_evidence_links", client.sink)
        self.assertIn("audit_events", client.sink)
        self.assertEqual(client.sink["workflow_runs"][0]["workflow_run_id"], run.workflow_run_id)

    def test_noop_trace_recorder_returns_stable_trace_reference(self) -> None:
        recorder = NoOpTraceRecorder()
        trace_ref = recorder.record_model_call(
            trace_id="trace_001",
            prompt_version_namespace="fund_ops.investor_onboarding.subscription_doc_prompt_v1",
            model_route_namespace="fund_ops.investor_onboarding.claude_route",
            metadata={"latency_ms": 25},
        )

        self.assertEqual(trace_ref, "mlflow://traces/trace_001")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the new tests to confirm they fail**

```bash
cd /home/user/agentic-platform && python -m pytest tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests -v 2>&1 | head -40
```

Expected: All 6 tests FAIL. The `upsert` tests fail with `AttributeError: '_FakeSupabaseTable' object has no attribute 'upsert'` because the fake client is not updated yet. (The file you just wrote **does** add `upsert` to the fake, so they will actually fail differently — they fail because `SupabasePlatformStore._upsert` doesn't exist yet, so the methods still call `_insert`.) Confirm at least the upsert-path tests show FAIL.

---

### Task 2: Add `_upsert` to `SupabasePlatformStore` and fix the five update methods

**Files:**
- Modify: `platform/agentic_platform/storage/supabase_store.py`

- [ ] **Step 1: Add `_upsert` method and patch the five update methods**

Replace the entire content of `platform/agentic_platform/storage/supabase_store.py` with:

```python
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any, Dict

from agentic_platform.storage.memory import InMemoryPlatformStore


def _serialize(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return _serialize(asdict(value))
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize(item) for item in value]
    return value


class SupabasePlatformStore(InMemoryPlatformStore):
    """Supabase-backed store that keeps an in-memory mirror for local workflows."""

    def __init__(self, client: Any) -> None:
        super().__init__()
        self.client = client

    @classmethod
    def from_credentials(cls, *, url: str, service_role_key: str) -> "SupabasePlatformStore":
        try:
            from supabase import create_client
        except ModuleNotFoundError as exc:
            raise RuntimeError("supabase package is required to use SupabasePlatformStore") from exc

        return cls(client=create_client(url, service_role_key))

    def _insert(self, table: str, payload: Dict[str, Any]) -> None:
        self.client.table(table).insert(_serialize(payload)).execute()

    def _upsert(self, table: str, payload: Dict[str, Any]) -> None:
        self.client.table(table).upsert(_serialize(payload)).execute()

    def create_workflow_run(self, **kwargs: Any):
        run = super().create_workflow_run(**kwargs)
        self._insert("workflow_runs", asdict(run))
        return run

    def add_document(self, run, filename: str, content_type: str, content: bytes):
        record = super().add_document(run, filename, content_type, content)
        self._insert("documents", asdict(record))
        return record

    def add_chunk(self, document, text: str, order: int):
        chunk = super().add_chunk(document, text, order)
        self._insert("document_chunks", asdict(chunk))
        return chunk

    def update_processing_state(self, workflow_run_id: str, actor_id: str, next_state):
        super().update_processing_state(workflow_run_id, actor_id, next_state)
        self._upsert("workflow_runs", asdict(self.workflow_runs[workflow_run_id]))

    def update_review_status(self, workflow_run_id: str, actor_id: str, next_status, comment=None):
        review = super().update_review_status(workflow_run_id, actor_id, next_status, comment)
        self._upsert("workflow_runs", asdict(self.workflow_runs[workflow_run_id]))
        self._insert("review_records", asdict(review))
        return review

    def comment_on_review(self, workflow_run_id: str, actor_id: str, comment: str):
        review = super().comment_on_review(workflow_run_id, actor_id, comment)
        self._upsert("workflow_runs", asdict(self.workflow_runs[workflow_run_id]))
        self._insert("review_records", asdict(review))
        return review

    def mark_evaluation_candidate(self, workflow_run_id: str, actor_id: str, output_id: str):
        candidate = super().mark_evaluation_candidate(workflow_run_id, actor_id, output_id)
        self._upsert("workflow_runs", asdict(self.workflow_runs[workflow_run_id]))
        self._insert("evaluation_candidates", asdict(candidate))
        return candidate

    def record_model_call(self, record):
        super().record_model_call(record)
        self._insert("model_calls", asdict(record))

    def record_ai_output(self, output):
        super().record_ai_output(output)
        self._insert("ai_outputs", asdict(output))

    def record_evidence_link(self, link):
        super().record_evidence_link(link)
        self._insert("output_evidence_links", asdict(link))

    def record_transition(self, workflow_run_id: str, actor_id: str, field_name: str, previous_value: str, next_value: str, environment):
        super().record_transition(workflow_run_id, actor_id, field_name, previous_value, next_value, environment)
        self._insert("workflow_state_transitions", asdict(self.workflow_state_transitions[-1]))

    def create_write_action(self, **kwargs: Any):
        record = super().create_write_action(**kwargs)
        self._insert("write_action_records", asdict(record))
        return record

    def transition_write_action(self, **kwargs: Any):
        record = super().transition_write_action(**kwargs)
        self._upsert("write_action_records", asdict(record))
        return record

    def emit_audit(self, **kwargs: Any):
        event = super().emit_audit(**kwargs)
        self._insert("audit_events", asdict(event))
        return event
```

- [ ] **Step 2: Run the upsert-path unit tests to verify they now pass**

```bash
cd /home/user/agentic-platform && python -m pytest tests/integration/test_supabase_mlflow_adapters.py -v 2>&1
```

Expected output:
```
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests::test_comment_on_review_uses_upsert_for_workflow_run
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests::test_mark_evaluation_candidate_uses_upsert_for_workflow_run
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests::test_review_records_and_evaluation_candidates_still_use_insert
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests::test_transition_write_action_uses_upsert
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests::test_update_processing_state_uses_upsert
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseUpsertPathTests::test_update_review_status_uses_upsert_for_workflow_run
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseMlflowAdapterTests::test_noop_trace_recorder_returns_stable_trace_reference
PASSED tests/integration/test_supabase_mlflow_adapters.py::SupabaseMlflowAdapterTests::test_supabase_store_persists_core_records
8 passed
```

- [ ] **Step 3: Run the full test suite to confirm no regressions**

```bash
cd /home/user/agentic-platform && python -m pytest --tb=short 2>&1
```

Expected: all tests pass. If any fail, investigate before proceeding.

- [ ] **Step 4: Commit**

```bash
git add platform/agentic_platform/storage/supabase_store.py tests/integration/test_supabase_mlflow_adapters.py
git commit -m "fix: use upsert for workflow_run and write_action update paths"
```

---

### Task 3: Create the RLS migration SQL file

**Files:**
- Create: `infra/migrations/001_enable_rls.sql`

- [ ] **Step 1: Create the migrations directory and SQL file**

```bash
mkdir -p /home/user/agentic-platform/infra/migrations
```

Create `infra/migrations/001_enable_rls.sql` with this exact content:

```sql
ALTER TABLE public.workflow_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.model_calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_outputs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.output_evidence_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.review_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evaluation_candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_state_transitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.write_action_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_events ENABLE ROW LEVEL SECURITY;
```

- [ ] **Step 2: Commit**

```bash
git add infra/migrations/001_enable_rls.sql
git commit -m "feat: add RLS enable migration for all 11 platform tables"
```

---

### Task 4: Apply the RLS migration to the live Supabase project

**Project ID:** `wuzdcwelhtfubkpjaogc`

This step uses the Supabase MCP tool directly — no shell command. It is not reversible without running `ALTER TABLE … DISABLE ROW LEVEL SECURITY` for each table.

- [ ] **Step 1: Apply the migration via Supabase MCP**

Use the `mcp__ab732e8d-c43d-4731-8532-19529bddd06d__apply_migration` tool with:
- `project_id`: `wuzdcwelhtfubkpjaogc`
- `name`: `enable_rls`
- `query`: the full SQL from `infra/migrations/001_enable_rls.sql` (all 11 ALTER TABLE statements)

Expected: tool returns success with no error. Each `ALTER TABLE` is idempotent if RLS is already enabled on that table.

- [ ] **Step 2: Verify RLS is active via Supabase MCP advisors**

Use the `mcp__ab732e8d-c43d-4731-8532-19529bddd06d__get_advisors` tool with `project_id: wuzdcwelhtfubkpjaogc`.

Expected: The `rls_disabled_in_public` advisor returns no findings (empty list, or the 11 tables are absent from the advisor results). If any table still appears as an RLS advisory finding, re-run the migration for that table.

---

### Task 5: Write the `.env` file

`.env` is already in `.gitignore` and must never be committed. This file is written from environment variables that are already present in the runtime environment.

- [ ] **Step 1: Write `.env`**

```bash
cat > /home/user/agentic-platform/.env <<'EOF'
AGENTIC_ENVIRONMENT=dev
PLATFORM_STORE_BACKEND=supabase
GATEWAY_MODEL_MODE=mock
POLICY_VERSION=policy_v1
SUPABASE_URL=https://wuzdcwelhtfubkpjaogc.supabase.co
SUPABASE_SERVICE_ROLE_KEY=${SUPABASE_SERVICE_ROLE_KEY}
MLFLOW_TRACKING_URI=file:./mlruns
EOF
```

Wait — the heredoc above will not expand `${SUPABASE_SERVICE_ROLE_KEY}` because of the quoted `'EOF'`. Use this instead:

```bash
printf 'AGENTIC_ENVIRONMENT=dev\nPLATFORM_STORE_BACKEND=supabase\nGATEWAY_MODEL_MODE=mock\nPOLICY_VERSION=policy_v1\nSUPABASE_URL=https://wuzdcwelhtfubkpjaogc.supabase.co\nSUPABASE_SERVICE_ROLE_KEY=%s\nMLFLOW_TRACKING_URI=file:./mlruns\n' "$SUPABASE_SERVICE_ROLE_KEY" > /home/user/agentic-platform/.env
```

- [ ] **Step 2: Verify the file was written and is not staged**

```bash
head -5 /home/user/agentic-platform/.env && git status /home/user/agentic-platform/.env
```

Expected: first 5 lines show correct values. `git status` output shows `.env` is untracked and ignored (not listed, or listed under "ignored" if you run `git status --ignored`). If git shows `.env` as untracked and NOT ignored, stop and check `.gitignore` — do not commit it.

---

### Task 6: Create the live integration test file

**Files:**
- Create: `tests/integration/test_supabase_live.py`

Each test skips when `PLATFORM_STORE_BACKEND != "supabase"`. Tests clean up after themselves by deleting the `workflow_run_id`; ON DELETE CASCADE removes all child rows.

- [ ] **Step 1: Create `tests/integration/test_supabase_live.py`**

```python
from __future__ import annotations

import os
import unittest

from agentic_platform.contracts.enums import (
    Environment,
    ProcessingState,
    ReviewStatus,
    RiskLevel,
    WriteActionState,
)
from agentic_platform.runtime.bootstrap import build_platform_store
from agentic_platform.runtime.config import load_runtime_config


def _skip_if_not_supabase(test_self):
    if os.environ.get("PLATFORM_STORE_BACKEND") != "supabase":
        test_self.skipTest("requires PLATFORM_STORE_BACKEND=supabase")


class SupabaseLiveTests(unittest.TestCase):
    def setUp(self):
        _skip_if_not_supabase(self)
        config = load_runtime_config()
        self.store = build_platform_store(config)
        self._run_ids = []

    def tearDown(self):
        for run_id in self._run_ids:
            try:
                self.store.client.table("workflow_runs").delete().eq("workflow_run_id", run_id).execute()
            except Exception:
                pass

    def _create_run(self):
        run = self.store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="live_test_user",
            business_owner="live_owner",
            technical_owner="live_tech",
        )
        self._run_ids.append(run.workflow_run_id)
        return run

    def test_create_workflow_run(self):
        run = self._create_run()
        result = self.store.client.table("workflow_runs").select("workflow_run_id").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["workflow_run_id"], run.workflow_run_id)

    def test_update_processing_state(self):
        run = self._create_run()
        self.store.update_processing_state(run.workflow_run_id, "live_test_user", ProcessingState.TEXT_EXTRACTED)
        result = self.store.client.table("workflow_runs").select("processing_state").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["processing_state"], "text_extracted")

    def test_update_review_status(self):
        run = self._create_run()
        self.store.update_review_status(run.workflow_run_id, "live_reviewer", ReviewStatus.APPROVED, "approved in live test")
        wf_result = self.store.client.table("workflow_runs").select("review_status").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(wf_result.data[0]["review_status"], "approved")
        rr_result = self.store.client.table("review_records").select("review_id").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertGreaterEqual(len(rr_result.data), 1)

    def test_mark_evaluation_candidate(self):
        run = self._create_run()
        self.store.mark_evaluation_candidate(run.workflow_run_id, "live_reviewer", "output_live_001")
        wf_result = self.store.client.table("workflow_runs").select("evaluation_marker").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(wf_result.data[0]["evaluation_marker"], "candidate")
        ec_result = self.store.client.table("evaluation_candidates").select("candidate_id").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertGreaterEqual(len(ec_result.data), 1)

    def test_transition_write_action(self):
        run = self._create_run()
        wa = self.store.create_write_action(
            workflow_run_id=run.workflow_run_id,
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            tool_namespace="fund_ops.investor_onboarding.crm_write",
            target_system="crm",
            payload_reference="s3://test-bucket/live-payload.json",
            expected_effect="update_crm_record",
            proposer_actor_id="live_test_user",
        )
        self.store.transition_write_action(
            write_action_id=wa.write_action_id,
            actor_id="live_reviewer",
            next_state=WriteActionState.CONFIRMATION_REQUIRED,
        )
        result = self.store.client.table("write_action_records").select("state").eq("write_action_id", wa.write_action_id).execute()
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["state"], "write_action_confirmation_required")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Commit the live test file**

```bash
git add tests/integration/test_supabase_live.py
git commit -m "test: add live Supabase integration tests"
```

---

### Task 7: Run the live integration tests

- [ ] **Step 1: Run the live tests with `PLATFORM_STORE_BACKEND=supabase` set**

The environment variable is already set in this session. Run:

```bash
cd /home/user/agentic-platform && python -m pytest tests/integration/test_supabase_live.py -v 2>&1
```

Expected output:
```
PASSED tests/integration/test_supabase_live.py::SupabaseLiveTests::test_create_workflow_run
PASSED tests/integration/test_supabase_live.py::SupabaseLiveTests::test_update_processing_state
PASSED tests/integration/test_supabase_live.py::SupabaseLiveTests::test_update_review_status
PASSED tests/integration/test_supabase_live.py::SupabaseLiveTests::test_mark_evaluation_candidate
PASSED tests/integration/test_supabase_live.py::SupabaseLiveTests::test_transition_write_action
5 passed
```

If any test fails with a Postgres error, the most likely causes are:
- **`unique violation`** on `workflow_runs` — means the upsert fix from Task 2 was not applied correctly. Re-check `supabase_store.py`.
- **`insufficient_privilege`** — means `SUPABASE_SERVICE_ROLE_KEY` is not set or is wrong. Verify `.env` values.
- **`relation does not exist`** — means the schema is not provisioned. Check Supabase dashboard for table existence.
- **`new row violates row-level security`** — RLS is enabled but the key is not `service_role`. Verify the key in `.env` is the service role key, not the `anon` key.

- [ ] **Step 2: Run the full suite to confirm no regressions**

```bash
cd /home/user/agentic-platform && python -m pytest --tb=short 2>&1
```

Expected: all tests pass (live tests run, unit/integration tests pass).

- [ ] **Step 3: Push the branch**

```bash
git push -u origin claude/storage-wiring-plan-YCTkE
```

---

## Self-Review Against Spec

### Spec coverage check

| Spec requirement | Task covering it |
|---|---|
| Add `_upsert` method to `SupabasePlatformStore` | Task 2 |
| `update_processing_state` → `_upsert` | Task 2 |
| `update_review_status` → `_upsert` for `workflow_runs` | Task 2 |
| `comment_on_review` → `_upsert` for `workflow_runs` | Task 2 |
| `mark_evaluation_candidate` → `_upsert` for `workflow_runs` | Task 2 |
| `transition_write_action` → `_upsert` for `write_action_records` | Task 2 |
| `infra/migrations/001_enable_rls.sql` created | Task 3 |
| RLS applied via Supabase MCP | Task 4 |
| RLS verified via `get_advisors` | Task 4 |
| `.env` written from environment | Task 5 |
| `.env` not committed | Task 5 step 2 guard |
| `test_create_workflow_run` live test | Task 6 |
| `test_update_processing_state` live test | Task 6 |
| `test_update_review_status` live test | Task 6 |
| `test_mark_evaluation_candidate` live test | Task 6 |
| `test_transition_write_action` live test | Task 6 |
| Existing tests pass unchanged | Task 2 step 3, Task 7 step 2 |

All spec requirements are covered. No gaps found.

### Placeholder scan

No TBD, TODO, or "implement later" language found in the plan.

### Type consistency

- `_upsert(table: str, payload: Dict[str, Any])` — matches `_insert` signature exactly.
- `WriteActionState.CONFIRMATION_REQUIRED` — used in both Task 1 (unit test) and Task 6 (live test); consistent.
- `ProcessingState.TEXT_EXTRACTED` — used in both Task 1 (unit test) and Task 6 (live test); consistent.
- `ReviewStatus.APPROVED` — used in both Task 1 and Task 6; consistent.
- `build_platform_store(config)` called in Task 6; defined in `platform/agentic_platform/runtime/bootstrap.py` and already wired to `SupabasePlatformStore.from_credentials` when `store_backend == StoreBackend.SUPABASE`.
