# Production Storage Wiring — Design Spec

**Date:** 2026-05-24
**Scope:** Wire the existing `SupabasePlatformStore` adapter to the live Supabase project, fix the insert/upsert bug, enable RLS, and add a live integration test.

---

## Problem

The platform library has a `SupabasePlatformStore` adapter and a fully provisioned Supabase schema (11 tables, all correct columns and foreign keys). However, three gaps prevent it from working in production:

1. **Adapter bug** — `_insert` is used for both creates and updates. Updating an existing row (state change, review action, write action transition) causes a Postgres unique-violation error.
2. **RLS disabled** — All 11 tables have Row Level Security off. Anyone with the `anon` key can read or modify every row.
3. **No live verification** — Integration tests run against a fake Supabase client. No test confirms the adapter works against real Postgres.

---

## Supabase Project

- **Name:** `agentic_platform_storage`
- **Project ID:** `wuzdcwelhtfubkpjaogc`
- **URL:** `https://wuzdcwelhtfubkpjaogc.supabase.co`
- **Region:** `ap-northeast-1`
- **Schema:** Already provisioned — 11 tables with correct columns, enum types, and FK constraints.

---

## Design

### 1. Adapter Fix — `_insert` vs `_upsert`

Add a `_upsert` method to `SupabasePlatformStore` that calls `.upsert()` on the Supabase client (Postgres `INSERT … ON CONFLICT DO UPDATE`).

Apply `_upsert` to every operation that modifies an **existing** row:

| Method | Table | Change |
|---|---|---|
| `update_processing_state` | `workflow_runs` | `_insert` → `_upsert` |
| `update_review_status` | `workflow_runs` | `_insert` → `_upsert` |
| `comment_on_review` | `workflow_runs` | `_insert` → `_upsert` |
| `mark_evaluation_candidate` | `workflow_runs` | `_insert` → `_upsert` |
| `transition_write_action` | `write_action_records` | `_insert` → `_upsert` |

All other `_insert` calls create new rows and are unchanged.

Note: `review_records`, `evaluation_candidates`, `model_calls`, `ai_outputs`, `output_evidence_links`, `audit_events`, and `workflow_state_transitions` are always new rows — no upsert needed.

### 2. RLS — Enable + Service Role Bypass

In Supabase, `service_role` bypasses RLS automatically. Enabling RLS with no `anon`/`authenticated` policies locks those roles out completely — the correct posture for a server-to-server platform.

SQL is saved to `infra/migrations/001_enable_rls.sql` and applied via Supabase MCP:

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

### 3. Credentials — `.env` File

Write `.env` from environment variables already present in the runtime environment. File is already in `.gitignore`.

Required values:
- `AGENTIC_ENVIRONMENT=dev`
- `PLATFORM_STORE_BACKEND=supabase`
- `GATEWAY_MODEL_MODE=mock`
- `POLICY_VERSION=policy_v1`
- `SUPABASE_URL=https://wuzdcwelhtfubkpjaogc.supabase.co`
- `SUPABASE_SERVICE_ROLE_KEY=<from environment>`
- `MLFLOW_TRACKING_URI=file:./mlruns`

### 4. Live Integration Test

New file: `tests/integration/test_supabase_live.py`

Guard at the top of each test skips when not running against real Supabase:
```python
if os.environ.get("PLATFORM_STORE_BACKEND") != "supabase":
    self.skipTest("requires PLATFORM_STORE_BACKEND=supabase")
```

Test cases:
1. `test_create_workflow_run` — row appears in Supabase `workflow_runs`
2. `test_update_processing_state` — row updated, no duplicate key error
3. `test_update_review_status` — `workflow_runs` row updated, new `review_records` row inserted
4. `test_mark_evaluation_candidate` — `workflow_runs` row updated, new `evaluation_candidates` row inserted
5. `test_transition_write_action` — `write_action_records` row updated, no duplicate key error

Each test cleans up after itself by deleting the created `workflow_run_id`; FK `ON DELETE CASCADE` removes child rows automatically.

---

## Files Changed

| File | Action |
|---|---|
| `platform/agentic_platform/storage/supabase_store.py` | Add `_upsert`, fix 5 update paths |
| `infra/migrations/001_enable_rls.sql` | New — RLS migration SQL |
| `.env` | Write credentials (not committed) |
| `tests/integration/test_supabase_live.py` | New — live integration tests |

---

## Acceptance Criteria

- [ ] All existing unit and integration tests pass unchanged
- [ ] `tests/integration/test_supabase_live.py` passes with `PLATFORM_STORE_BACKEND=supabase`
- [ ] Running the full document review e2e test with `PLATFORM_STORE_BACKEND=supabase` produces rows in all 11 Supabase tables
- [ ] RLS is enabled on all 11 tables (no `rls_disabled` advisory from Supabase MCP)
- [ ] `.env` is present and not committed to git
