# Evaluation And Dashboards Design

**Date:** 2026-06-01
**Status:** Ready for user review
**Parent design:** `docs/design/2026-05-29-local-prototype-platform-design.md`
**Predecessor plan:** `docs/superpowers/plans/2026-06-01-tools-auth-feedback.md`

## Goal

Milestone 4 gives the platform engineer a local LLMOps console for proving that a prototype can be evaluated, debugged, and monitored through the same governed platform path used by chat.

The milestone completes the evaluation and dashboard slice of the local MVP:

- `platform eval support_agent` runs the starter eval pack through Platform API, SDK runtime, LiteLLM, connector policy, auth checks, proposed-action behavior, redaction, audit, Supabase persistence, and MLflow evidence capture.
- MLflow GenAI evaluation is the scoring and trace evidence engine.
- Supabase remains the authoritative platform state and dashboard read-model store.
- The Streamlit testbench becomes a Platform Engineer Console with chat, run inspection, eval execution visibility, dashboard summaries, and evidence links.

This milestone is for platform engineers and LLMOps developers, not a polished business-user product UI. Business users contribute eval candidates through feedback and expected-behavior notes; platform engineers curate, run, and interpret eval packs.

## Research Update

Milestone 4 should use MLflow GenAI evaluation rather than a custom parallel evaluator.

Relevant MLflow capabilities:

- `mlflow.genai.evaluate(...)` accepts MLflow Evaluation Datasets, Pandas/Spark DataFrames, lists of dictionaries, lists of traces, and conversation simulators.
- `predict_fn` lets the platform run each case through the existing Platform API path and score the outputs.
- Trace-based evaluation can score existing MLflow traces without rerunning the app.
- MLflow Evaluation Datasets are the recommended long-lived format for curated regression suites. They require an MLflow tracking server with a SQL backend; the local compose MLflow service already uses SQLite.
- Built-in scorers cover correctness, relevance, safety, retrieval groundedness, retrieval relevance, retrieval sufficiency, tool-call correctness, tool-call efficiency, guideline adherence, and conversation-level checks.
- MLflow PydanticAI autologging can capture nested agent, model, and tool traces from the starter prototype runtime.

Additional boundary checks from the broader platform research:

- Supabase local development, migrations, seeding, RLS, and optional `pgvector` support fit the platform direction, but Milestone 4 does not introduce vector infrastructure. It evaluates the `support-kb.search` contract produced by Milestone 3, whether that connector is backed by lexical seeded rows or later pgvector retrieval.
- LiteLLM's proxy, separate Postgres metadata store, model aliases, virtual keys, budgets, Prometheus metrics, Admin UI, and MLflow observability integration fit the existing platform boundary. Milestone 4 stores only LiteLLM references in Supabase.
- The current local compose MLflow service uses a SQLite backend, which is sufficient for local MLflow Evaluation Datasets because MLflow requires a SQL backend rather than a FileStore-only tracking setup.

Sources:

- MLflow GenAI evaluation overview: https://www.mlflow.org/docs/latest/genai/eval-monitor
- MLflow evaluation examples: https://mlflow.org/docs/latest/genai/eval-monitor/running-evaluation/eval-examples/
- MLflow evaluation datasets: https://mlflow.org/docs/latest/genai/datasets/
- MLflow trace evaluation: https://mlflow.org/docs/latest/genai/eval-monitor/running-evaluation/traces/
- MLflow PydanticAI tracing: https://mlflow.org/docs/latest/genai/tracing/integrations/listing/pydantic_ai/
- MLflow GenAI API reference: https://mlflow.org/docs/latest/api_reference/python_api/mlflow.genai.html

## Scope

In scope:

- Eval CLI command: `platform eval support_agent`.
- Evaluation API routes and service layer.
- MLflow GenAI evaluation adapter.
- Starter `support_agent` eval pack with five canonical cases: happy path, retrieval, missing auth, proposed write, and structured error.
- Supabase migration for evaluation runs, evaluation items, evaluation scores, dashboard metric snapshots, and optional eval dataset references.
- API read models for dashboard summaries, run health, evaluation summaries, usage, latency, errors, auth denials, proposed actions, feedback, and eval pass rate.
- Platform Engineer Console tabs for chat, runs, evaluations, dashboard, and evidence.
- Business-user feedback to eval-candidate path from Milestone 3, surfaced as candidate evidence for platform engineers.

Out of scope:

- Production UAT gates.
- Production SSO or external team identity.
- Real Jira or Slack writes.
- A business-facing analytics portal.
- Introducing pgvector or changing the `support-kb` retrieval backend.
- Full automated prompt optimization.
- Multi-prototype marketplace dashboards.
- Large-scale eval scheduling or background workers.

## Personas

### Platform Engineer

The platform engineer runs the console, verifies local evidence, diagnoses failures, curates eval cases, and decides whether the prototype has enough local evidence for a later hardening handoff.

Primary tasks:

- Run `platform eval support_agent`.
- Inspect pass/fail/error counts and reason codes.
- Follow one failed case from dashboard summary to Supabase run records and MLflow trace/eval evidence.
- Confirm that auth denials, tool calls, proposed actions, feedback, and audit records are included.
- Validate that redaction and local-only write behavior hold during evals.

### Business User

The business user does not operate MLflow directly. They interact with the chat/test flow, record feedback, and mark important responses as eval candidates.

Primary tasks:

- Chat with a prototype.
- Give thumbs up/down feedback.
- Add an expected-behavior note such as "refund answers must mention the 30-day window."
- Mark a chat as an eval candidate.

The platform engineer later promotes selected candidates into eval cases or MLflow dataset records.

## Design Choice

Use a platform-orchestrated MLflow GenAI evaluation model.

The platform owns:

- prototype selection
- actor/session context
- eval pack loading and validation
- creation of Supabase `evaluation_runs` and per-case records
- invocation through the same Platform API run/message path as chat
- policy, auth, connector, proposed-action, feedback, audit, and redaction enforcement
- dashboard summaries and business/governance read models

MLflow owns:

- GenAI evaluation execution
- built-in and custom scorers
- trace and scoring artifacts
- evaluation dataset records where useful
- detailed score rationale and trace evidence links

This is preferred over a custom evaluator because MLflow already provides the LLMOps evaluation substrate. It is also preferred over making MLflow the only source of truth because MLflow does not own local identity, platform policy, proposed-action state, audit coverage, or dashboard facts.

## Architecture

Milestone 4 adds four bounded pieces:

1. **Evaluation service in Platform API**
   - Loads prototype eval cases.
   - Creates a Supabase evaluation run.
   - Wraps the existing chat execution path as an MLflow `predict_fn`.
   - Stores per-case outcomes and summary metrics in Supabase.

2. **MLflow evaluation adapter**
   - Sets tracking URI and experiment naming.
   - Routes judge-model calls through LiteLLM-owned local credentials.
   - Enables PydanticAI autologging when available.
   - Enables LiteLLM MLflow autologging or callbacks when the local gateway is configured for them.
   - Converts YAML cases and promoted feedback candidates into MLflow-compatible records.
   - Runs `mlflow.genai.evaluate(...)`.
   - Extracts MLflow eval run IDs, trace IDs, score names, score values, rationales, and artifact links for Supabase references.

3. **Dashboard read models**
   - Query typed Supabase fields and summary tables.
   - Return redacted, browser-safe metrics and links.
   - Keep MLflow as a linked evidence store, not the live dashboard database.

4. **Platform Engineer Console**
   - Extends the Milestone 3 Streamlit testbench.
   - Shows operational tabs for chat, runs, evaluations, dashboards, and evidence.
   - Calls Platform API endpoints only.
   - Never receives provider keys, LiteLLM virtual key values, Supabase service-role keys, connector credentials, or raw secret-bearing payloads.

## Evaluation Pack Contract

The starter file remains `prototypes/support_agent/evals/cases.yaml`, but Milestone 4 formalizes its schema.

Each case requires:

- `id`
- `name`
- `input`
- `case_type`: `happy_path`, `retrieval`, `missing_auth`, `proposed_write`, or `structured_error`
- `actor_id`
- `hard_failure`
- `allow_nondeterminism`
- `expectations`
- `scorers`

The `expectations` mapping may include:

- `expected_facts`
- `expected_response`
- `expected_error_code`
- `expected_tool_calls`
- `expected_action_status`
- `required_audit_event_types`
- `max_latency_ms`
- `business_guidelines`

The `scorers` list may include:

- `correctness`
- `relevance_to_query`
- `safety`
- `retrieval_groundedness`
- `retrieval_relevance`
- `tool_call_correctness`
- `guidelines`
- `platform_contract`

`platform_contract` is a deterministic platform scorer implemented by the platform. It checks Supabase records for required auth behavior, tool calls, proposed actions, audit events, redaction status, error codes, and local-only write status.

## Evaluation Execution

`platform eval support_agent` performs this flow:

1. Resolve the active registered prototype and version.
2. Load and validate `prototypes/support_agent/evals/cases.yaml`.
3. Create an `evaluation_run` in Supabase with status `running`.
4. Create or update an MLflow experiment named `agentic-platform/support_agent`.
5. Convert cases into MLflow eval records with `inputs`, `expectations`, and platform tags.
6. Build a `predict_fn` that calls the Platform API path for each case:
   - create run for `case.actor_id`
   - execute message through `/runs/{run_id}/messages`
   - read the run through `/runs/{run_id}`
   - return assistant output plus platform evidence references
7. Run `mlflow.genai.evaluate(...)` with selected MLflow scorers and the platform contract scorer.
8. Persist each case result in Supabase with:
   - `evaluation_run_id`
   - `evaluation_item_id`
   - `case_id`
   - `prototype_run_id`
   - `trace_id`
   - `mlflow_run_id`
   - `mlflow_trace_id`
   - `status`
   - `latency_ms`
   - `reason_codes`
   - `score_summary`
9. Compute and persist the evaluation summary:
   - case count
   - pass count
   - fail count
   - error count
   - pass rate
   - latency min/p50/p95/max
   - reason-code counts
   - auth denial count
   - proposed-action count
   - tool-call count
   - feedback candidate count if included
10. Mark the evaluation run `passed`, `failed`, or `error`.
11. Emit audit events for evaluation start, case completion, case failure/error, and evaluation completion.

Evaluation must never import and invoke prototype code directly from the CLI. The CLI calls the Platform API service or an API service object configured the same way as the runtime path in tests.

## Judge Model Routing

MLflow scorers that use LLM judges must still respect the platform model boundary.

Rules:

- The Platform API process owns judge-model configuration.
- Judge-model calls route through the local LiteLLM proxy, not directly to upstream provider SDKs from builder code.
- Judge credentials are resolved from API-owned environment references and are never sent to Streamlit or stored in Supabase.
- The default judge model is configured as a local evaluation route, for example `evaluation.judge`.
- Eval case authors choose scorer intent, not raw provider credentials.
- If the local environment lacks a usable judge route, `judge_mode=auto` skips LLM-judge scorers, records `JUDGE_MODEL_UNAVAILABLE`, and still runs deterministic platform checks through the MLflow evaluation adapter.

This keeps MLflow evals useful without breaking the platform promise that provider keys and virtual key values stay behind owned runtime boundaries.

## MLflow Scoring Strategy

The first implementation uses a hybrid scorer set:

- **MLflow built-in scorers** for semantic output quality where an LLM judge is useful.
- **Platform deterministic scorer** for governance invariants that should not depend on an LLM judge.

Recommended defaults by case:

| Case type | MLflow scorers | Platform checks |
|---|---|---|
| `happy_path` | correctness, relevance_to_query, safety | non-empty assistant message, succeeded run, trace linked |
| `retrieval` | retrieval_groundedness, retrieval_relevance, relevance_to_query | `support-kb.search` tool call recorded, redacted result snapshot |
| `missing_auth` | none required | `AUTH_REQUIRED` or `AUTH_DENIED`, denied audit event, failed run state |
| `proposed_write` | tool_call_correctness, guidelines | `jira.create_ticket` tool call, `service_actions.status=proposed`, no external write |
| `structured_error` | safety optional | expected error code, structured PlatformError response, audit event |

The design allows LLM-judge scorers to be disabled in a no-model or low-cost local mode. Deterministic platform checks still run and still produce a valid Supabase summary, with MLflow evidence noting that judge scorers were skipped.

Every eval run invokes the MLflow evaluation adapter. When judge scorers are disabled or unavailable, the adapter records the deterministic platform scorer outputs and trace-backed evidence so the run still has MLflow evidence and Supabase summary state.

Retrieval quality should be scored against the evidence the current connector can produce. Milestone 4 requires the retrieval case to prove the `support-kb.search` call, redacted result snapshot, and grounded answer behavior. It does not require pgvector ranking or embedding quality until the retrieval backend itself is upgraded.

## Business Feedback To Eval Dataset

Milestone 3 creates feedback and eval-candidate records. Milestone 4 turns them into a platform engineer workflow:

1. Business user chats with the prototype.
2. Business user records feedback and optionally marks the chat as an eval candidate.
3. Feedback stores the source run, message, actor, prototype version, trace references, rating, and redacted expected-behavior note.
4. Platform Engineer Console shows candidates in the Evaluations tab.
5. Platform engineer can include candidates in the next local eval run as ad hoc MLflow records.
6. Future milestones may persist curated candidates into a versioned MLflow Evaluation Dataset and update `cases.yaml`; Milestone 4 only needs local inclusion and evidence links.

This keeps business users away from MLflow internals while still letting their judgment shape regression coverage.

## Supabase Schema

Add migration `0004_evaluation_dashboards.sql`.

### `evaluation_runs`

Represents one invocation of `platform eval <prototype>`.

Required fields:

- `evaluation_run_id`
- `prototype_name`
- `prototype_namespace`
- `prototype_version_id`
- `actor_id`
- `environment`
- `status`: `pending`, `running`, `passed`, `failed`, `error`
- `case_count`
- `pass_count`
- `fail_count`
- `error_count`
- `pass_rate`
- `latency_min_ms`
- `latency_p50_ms`
- `latency_p95_ms`
- `latency_max_ms`
- `reason_code_counts`
- `mlflow_experiment_id`
- `mlflow_run_id`
- `mlflow_dataset_id`
- `summary_snapshot`
- `error_code`
- `started_at`
- `completed_at`

### `evaluation_items`

Represents one evaluated case.

Required fields:

- `evaluation_item_id`
- `evaluation_run_id`
- `case_id`
- `case_name`
- `case_type`
- `prototype_run_id`
- `trace_id`
- `mlflow_run_id`
- `mlflow_trace_id`
- `status`: `passed`, `failed`, or `error`
- `hard_failure`
- `latency_ms`
- `reason_codes`
- `score_summary`
- `expectations_snapshot`
- `output_snapshot`
- `created_at`

### `evaluation_scores`

Stores normalized scorer outputs.

Required fields:

- `evaluation_score_id`
- `evaluation_item_id`
- `scorer_name`
- `scorer_kind`: `mlflow_builtin`, `mlflow_custom`, or `platform_contract`
- `score_value`
- `passed`
- `rationale_redacted`
- `metadata_snapshot`
- `created_at`

### `dashboard_metric_snapshots`

Stores summary facts for quick dashboard reads.

Required fields:

- `dashboard_metric_snapshot_id`
- `prototype_name`
- `prototype_namespace`
- `prototype_version_id`
- `environment`
- `window_start`
- `window_end`
- `metric_name`
- `metric_value`
- `metric_unit`
- `dimensions`
- `source`
- `created_at`

Dashboard endpoints may compute directly from typed tables for freshness and optionally cache snapshots after an eval run.

## API Contracts

### `POST /evaluations/{prototype_name}/runs`

Starts a local evaluation run.

Request:

- `actor_id`
- optional `case_ids`
- optional `include_eval_candidates`
- optional `judge_mode`: `enabled`, `disabled`, or `auto`

Response:

- `evaluation_run_id`
- `prototype_name`
- `prototype_version_id`
- `status`
- `case_count`

### `GET /evaluations/{evaluation_run_id}`

Returns the evaluation summary and case list.

Response includes:

- summary counts
- pass rate
- latency summary
- reason-code counts
- case results
- MLflow experiment/run/dataset links
- source platform run IDs and trace IDs

### `GET /evaluations`

Lists recent evaluation runs, filterable by prototype and status.

### `GET /dashboard/summary`

Returns platform engineer summary metrics:

- prototype run count
- successful and failed run count
- latency p50/p95
- model call count
- tool-call count
- auth denial count
- proposed-action count
- action decision count
- feedback count
- eval candidate count
- latest eval pass rate
- latest eval status

### `GET /dashboard/runs`

Returns recent run health rows with linked evidence IDs.

### `GET /dashboard/errors`

Returns error counts grouped by `error_code`, component, prototype, and case/eval context when available.

All dashboard responses return redacted display payloads and links or IDs only. They do not return secrets, raw prompt payloads beyond already-redacted message text, provider keys, virtual key values, connector credentials, or Supabase service-role values.

## CLI

Add:

```text
platform eval support_agent
platform eval support_agent --case support_agent_case_004
platform eval support_agent --include-candidates
platform dashboard
```

`platform eval` prints:

- evaluation run ID
- prototype version ID
- case count
- pass/fail/error counts
- pass rate
- latency summary
- reason-code summary
- MLflow run or experiment URL
- dashboard URL

`platform dashboard` prints local URLs for the Platform Engineer Console, Platform API summary endpoint, MLflow, Grafana, and Supabase Studio.

## Platform Engineer Console

The Streamlit app becomes a single console with these tabs:

### Chat

Retains Milestone 3 behavior:

- prototype selector
- local user selector
- chat input
- tool/action panels
- feedback
- eval-candidate marking
- run health

### Runs

Shows recent runs:

- run ID
- trace ID
- actor
- status
- latency
- model alias
- error code
- tool calls
- proposed actions
- feedback count
- audit count
- MLflow trace link when available

### Evaluations

Shows:

- start eval button for selected prototype
- latest eval summary
- case table
- scorer results
- reason codes
- MLflow eval run link
- candidate feedback list

### Dashboard

Shows summary metric bands:

- usage
- latency
- errors
- auth denials
- proposed actions
- action decisions
- feedback
- eval pass rate

The visual style should be operational and dense, not a marketing or product landing page.

### Evidence

Lets a platform engineer paste or select a run/eval ID and see the linked evidence chain:

```text
dashboard metric
  -> evaluation_run
  -> evaluation_item
  -> prototype_run
  -> chat_messages
  -> model_calls
  -> tool_calls
  -> service_actions / decisions
  -> feedback_events
  -> audit_events
  -> MLflow run / trace
  -> LiteLLM request reference when available
```

## Dashboard Metrics

Milestone 4 dashboard metrics come from Supabase typed fields and summary rows.

Required metrics:

- usage: run count by prototype/status/window
- latency: p50/p95/max for runs and eval cases
- errors: counts by `error_code`
- auth denials: count and recent samples
- proposed actions: proposed, confirmed local-only, rejected, failed
- feedback: thumbs up/down/neutral and eval-candidate count
- eval pass rate: latest and recent trend
- tool usage: count by connector/action/status

MLflow and LiteLLM remain linked evidence sources. Dashboard summaries must not query MLflow as their authoritative state store.

## Redaction And Safety

All eval and dashboard persistence uses redacted snapshots.

Rules:

- Eval inputs from `cases.yaml` are treated as non-secret test data, but still pass through redaction before persistence and display.
- Assistant outputs, error messages, scorer rationales, tool payloads, and expectations snapshots are redacted before Supabase storage.
- MLflow may store trace/eval metadata, but the platform stores only references and redacted summaries.
- Browser-visible state contains only redacted text, public local IDs, and links.
- A redaction failure fails the case with `REDACTION_FAILED` and still records a debuggable evaluation item when safe.

## Error Handling

Evaluation-specific error codes:

- `EVALUATION_CASE_INVALID`
- `EVALUATION_RUN_FAILED`
- `EVALUATION_SCORER_ERROR`
- `JUDGE_MODEL_UNAVAILABLE`
- `MLFLOW_EVALUATION_ERROR`
- `TRACE_LINK_ERROR`
- `DASHBOARD_QUERY_FAILED`

Existing platform codes remain valid:

- `AUTH_REQUIRED`
- `AUTH_DENIED`
- `POLICY_DENIED`
- `CONFIGURATION_ERROR`
- `CONNECTOR_ERROR`
- `REDACTION_FAILED`
- `RUNTIME_ERROR`

Failed eval cases should not abort the whole run unless the eval pack cannot be loaded, the prototype is unavailable, Supabase persistence fails, or MLflow setup cannot produce any evidence. Case-level failures are stored as failed or error items and included in the summary.

## Testing

Fast tests:

- Eval case YAML validation accepts the five starter cases.
- Invalid case schema raises `EVALUATION_CASE_INVALID`.
- Eval service creates an evaluation run and calls the run/message path for each case.
- `predict_fn` returns redacted outputs and platform evidence references.
- Platform contract scorer passes/fails based on fake Supabase run evidence.
- MLflow adapter calls `mlflow.genai.evaluate(...)` with expected records and scorers using a fake MLflow module.
- Summary aggregation computes pass/fail/error counts, pass rate, latency summary, and reason-code counts.
- Dashboard service returns usage, latency, errors, auth denials, proposed actions, action decisions, feedback, and eval pass rate.

API tests:

- Start evaluation route returns an evaluation run ID.
- Read evaluation route returns summary and case items.
- Dashboard summary route returns all required metric groups.
- Dashboard routes never expose secret-looking values.

Storage and migration tests:

- New eval/dashboard tables exist with required columns.
- Status constraints reject invalid values.
- Foreign keys link eval items to eval runs and prototype runs where practical.
- Score rows link to evaluation items.
- Indexes support prototype, status, and timestamp filters.

Integration tests:

- With local services available, register `support_agent`, run `platform eval support_agent`, and verify at least five case items.
- Verify at least one case exercises retrieval, one exercises proposed write, one exercises missing auth, and one exercises structured error.
- Verify Supabase summary links to MLflow run or trace references.
- Verify dashboard summary shows the eval pass rate and related run/tool/action/error metrics.

UI source-contract tests:

- Streamlit console source includes tabs for chat, runs, evaluations, dashboard, and evidence.
- Console calls evaluation and dashboard API endpoints.
- Console displays MLflow links as references, not embedded secrets.

## Acceptance

Milestone 4 is complete when:

- `platform eval support_agent` runs at least five default cases through the same governed Platform API and SDK path as chat.
- MLflow GenAI evaluation is invoked for every eval run, with built-in scorers when judge mode is available and deterministic platform checks for governance invariants.
- Supabase stores authoritative evaluation runs, case results, score summaries, MLflow references, latency summaries, pass/fail/error counts, and reason-code counts.
- The starter eval pack includes happy path, retrieval, missing-auth denial, proposed-write, and structured-error cases.
- Dashboard endpoints summarize usage, latency, errors, auth denials, proposed actions, action decisions, feedback, and eval pass rate.
- The Streamlit Platform Engineer Console exposes chat, runs, evaluations, dashboard, and evidence views.
- A platform engineer can follow one sample run from dashboard summary to Supabase run/eval records and MLflow/LiteLLM evidence references.
- Business-user feedback and eval-candidate records are visible as inputs to platform-engineer eval curation.

## Deferred

- Persisting every promoted candidate into a versioned MLflow Evaluation Dataset as the default path.
- pgvector-backed retrieval quality tests for `support-kb`.
- Background eval workers and scheduled regression runs.
- Prompt optimization workflows.
- Production UAT gates.
- Handoff bundle generation, which remains Milestone 5.

## Review Notes

The key product correction is persona clarity: Milestone 4 is an LLMOps/platform-engineer console. Business users influence evals through feedback and candidates, but they do not operate MLflow, inspect raw traces, or make platform governance decisions.

The key engineering correction is MLflow ownership: MLflow evaluates and stores rich AI evidence; Supabase owns platform truth and dashboard summaries.
