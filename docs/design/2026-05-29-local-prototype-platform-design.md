# Local Prototype Platform Design

**Date:** 2026-05-29
**Status:** Active canonical design for the fresh local-first rebuild
**Primary goal:** Make a business builder productive with a governed AI prototype on a local MacBook in about 30 minutes.

## Context

We are restarting from a clean local-first skeleton. The previous implementation is archived at `docs/archive/2026-05-29-legacy-code/`; the previous Claude-first platform specs are archived at `docs/archive/2026-05-29-legacy-specs/`.

This design is now the active product and engineering direction. It intentionally pivots from the old "harden a Claude chat prototype into a Document Review app" path to a broader local prototype platform where business builders write small Pydantic AI apps through `platform_sdk`.

The new platform optimizes for fast local authoring without throwing away governance discipline. A builder should be able to write prototype logic, run it locally, test it in chat, and automatically inherit platform-owned model routing, credential isolation, local workflow records, evaluation hooks, observability, and dashboard visibility.

## Canonical MVP Outcome

The first MVP is successful when a business builder can start from a fresh checkout and complete this local-only path in about 30 minutes:

1. Start the local platform with `platform dev up`.
2. Create or edit the starter `support_agent` prototype.
3. Register the prototype and pass metadata validation.
4. Chat with the prototype through the shared testbench as a seeded local user.
5. See one LiteLLM-routed model call, one `support-kb` retrieval call, and one fake Jira proposed action.
6. Confirm or reject the proposed Jira action locally without any real external write.
7. See Supabase run, message, model-call, tool-call, proposed-action, feedback, and audit records for the run.
8. See an MLflow trace or evaluation run reference linked from Supabase.
9. Run at least five starter evaluation cases.
10. Open a basic dashboard showing usage, latency, errors, feedback, proposed writes, and evaluation pass rate.
11. Generate a handoff bundle with status `local_only` or `team_hardening_candidate`.

Stack boot alone is not a complete MVP. The MVP must prove one governed prototype loop from builder code to chat, evidence, evaluation, dashboard, and handoff bundle.

The MVP remains explicitly local-only. A `team_hardening_candidate` handoff means the local evidence is organized enough to write a later hardening or UAT spec. It is not UAT readiness, production readiness, or approval to execute real business writes.

## Product Promise

The first useful experience should feel like this:

```python
from pydantic_ai import Agent, RunContext
from platform_sdk import (
    PlatformDeps,
    get_database,
    get_service,
    platform_model,
    requires_auth,
)

agent = Agent(
    platform_model("support.fast"),
    deps_type=PlatformDeps,
    instructions="You are a helpful customer support agent.",
)

@agent.tool
async def search_knowledge_base(
    ctx: RunContext[PlatformDeps],
    query: str,
) -> list[str]:
    async with get_database("support-kb", ctx=ctx) as db:
        return await db.vector_search(query, limit=5)

@agent.tool
@requires_auth
async def create_ticket(
    ctx: RunContext[PlatformDeps],
    issue: str,
    priority: str,
) -> dict:
    async with get_service("jira", ctx=ctx) as jira:
        return await jira.create_issue(issue, priority)

async def run_chat(message: str, deps: PlatformDeps) -> str:
    result = await agent.run(message, deps=deps)
    return result.output
```

The builder writes prototype logic. The Platform API and testbench own HTTP routes, local session creation, run creation, and context injection. Prototype code exposes a declared entrypoint such as `run_chat`, not a production web server.

The platform owns model routing, virtual keys, local service wiring, audit records, traces, evaluations, usage metrics, and the quick test UI.

## Scope Boundary

This design defines the local prototype platform. It does not claim `staging_uat` or production readiness.

| Phase | Purpose | Evidence |
|---|---|---|
| Local prototype | Builder can create, run, chat with, evaluate, and inspect a prototype locally. | Local stack, sample prototype, Supabase run records, MLflow traces, LiteLLM metrics, dashboard view. |
| Team hardening | A useful local prototype becomes a reviewed team app candidate. | Prototype manifest, owner metadata, risk notes, evaluation pack, tool policy, audit coverage, and handoff checklist. |
| UAT / production | Later phase after the local platform proves value. | Separate spec and release process. Not defined by this document. |

The local authoring API must be shaped so later hardening can add stricter policy, identity, deployment, and release gates around the same app shape.

## Design Principles

1. **SDK-first developer experience.** Builders import `platform_sdk` and avoid touching provider keys, database URLs, service credentials, tracing clients, or dashboard wiring.
2. **Local stack is real enough.** Local runtime uses self-hosted services on the MacBook where practical. Mocks are allowed for unavailable enterprise systems such as Jira or Slack, but the platform still records realistic access, policy, and audit events.
3. **LiteLLM is the LLM gateway.** Do not rebuild provider routing, virtual keys, spend tracking, budgets, rate limits, Prometheus metrics, or gateway admin UI in the first milestones.
4. **Supabase is local workflow truth.** Prototype registry, run state, chat messages, auth/session context, tool call records, service action proposals, evaluation candidates, and dashboard facts live in local Supabase.
5. **MLflow is AI evidence.** Model traces, evaluation runs, metrics, and feedback-linked experiments go to MLflow. Supabase stores MLflow run and trace references.
6. **One central testbench.** Every prototype gets an immediate chat surface through a shared Streamlit testbench that discovers registered prototypes.
7. **Governance starts locally.** Even local prototypes get owners, namespaces, risk notes, model aliases, tool declarations, audit events, and proposed-write behavior.
8. **Do not confuse local with production.** The local platform may use dev identities, fake services, and permissive local policies. Those records should make hardening easier, not imply production approval.

## Architecture

```text
Business-builder prototype
  -> platform_sdk
  -> Platform API
      -> prototype registry
      -> run/message/audit records
      -> connector policy checks
      -> evaluation API
  -> LiteLLM proxy
      -> provider routing
      -> virtual keys
      -> budgets/rate limits
      -> spend and Prometheus metrics
  -> Supabase local
      -> workflow truth
      -> registry and policy records
      -> dashboard facts
  -> MLflow
      -> traces
      -> evaluation runs
      -> AI behavior evidence
  -> Streamlit testbench / dashboards
```

The Platform API is the control point for registration, run records, local identity, connector policy, evaluation, and dashboard read models. LiteLLM remains the network gateway for model calls. Prototype code should not call upstream model providers directly.

## MVP Deployed Surface

The first MVP deploys only components that directly support the canonical builder loop.

| Surface | Builder value | Required MVP capability |
|---|---|---|
| Local dev orchestrator | Starts and diagnoses the platform without manual service wiring. | `platform dev up`, `down`, `status`, and `doctor` with health checks and clear recovery messages. |
| LiteLLM gateway | Gives prototypes governed local model access without exposing provider keys. | Proxy, Postgres metadata store, aliases, virtual keys, spend/latency metrics, and admin visibility. |
| Supabase local store | Keeps local workflow truth and audit evidence queryable. | Migrations, seed data, registry, identities, permissions, runs, messages, calls, actions, feedback, evaluations, and audits. |
| Platform API | Centralizes registration, local policy, run state, connector execution, feedback, and dashboard reads. | FastAPI service with typed request/response models and structured error responses. |
| `platform_sdk` | Gives builders a small Python API that hides infrastructure wiring. | Model alias resolution, auth wrapper, managed connectors, feedback/events, and context propagation. |
| Streamlit testbench | Lets builders test prototypes immediately. | Prototype selector, local user selector, chat, tool/action panels, feedback, evaluation marking, and run health. |
| Starter prototype | Proves the platform shape with one realistic example. | `support_agent` with chat, retrieval, auth-required proposed write, metadata, and eval cases. |
| Evaluation runner | Turns chats and cases into measurable local evidence. | `platform eval support_agent` with Supabase summaries and MLflow trace/evaluation references. |
| Basic dashboard | Makes the prototype health visible without custom BI work. | Usage, latency, error, feedback, proposed-write, and evaluation pass-rate views. |
| Handoff bundle | Packages local evidence for later team hardening. | Manifest, owners, risk notes, model route, connector policy, eval results, traces, audits, gaps, and local-only status. |

Anything not needed for that loop is deferred. Real Jira or Slack writes, production SSO, production release gates, Kubernetes, a multi-tenant portal, and a marketplace are not part of MVP 1.

## Local Runtime Stack

The local MacBook stack has these services:

| Service | Purpose | Default local port |
|---|---|---|
| LiteLLM proxy | LLM gateway, virtual keys, budgets, rate limits, spend, Prometheus metrics | `4000` |
| LiteLLM Admin UI | Model, key, team, and admin controls from LiteLLM | exposed through proxy UI |
| LiteLLM Postgres | Gateway metadata, virtual keys, spend records | internal compose port |
| Supabase local stack | Postgres, Auth, Storage, Studio, local workflow truth | Supabase CLI defaults |
| MLflow | Trace and evaluation evidence | `5000` |
| Prometheus | Scrape LiteLLM and platform metrics | `9090` |
| Grafana | Monitoring dashboards | `3000` |
| Platform API | Prototype registry, run records, testbench API, evaluation API | `8000` |
| Streamlit testbench | Quick chat UI for all prototypes | `8501` |

Supabase should run locally through the Supabase CLI/Docker stack for the first milestone. This gives the MacBook self-contained Postgres, Auth, Storage, and Studio while preserving migration workflows.

LiteLLM needs Postgres for virtual keys and spend tracking. Milestone 1 uses a separate `litellm-postgres` container in `services/litellm/` so LiteLLM metadata, migrations, and operational tables do not couple to the platform Supabase schema. Supabase remains the platform application database and self-contained workflow store.

Local runtime hardening requirements:

- `platform dev doctor` must verify Docker-compatible runtime availability, Supabase CLI availability, required ports, `.env` presence, and at least one usable upstream provider key or explicitly configured no-model dry-run mode.
- `platform dev up` must fail with actionable messages when a required port is occupied instead of starting a partial stack silently.
- Services must bind to localhost by default. The local stack must not intentionally expose Supabase, LiteLLM, MLflow, Grafana, or Platform API ports to a public interface.
- Service health checks must distinguish `starting`, `healthy`, `degraded`, and `unavailable`.
- Seed data must be deterministic enough for tests and docs to reference stable prototype names, local identities, model aliases, connector names, and eval cases.
- Local data reset must be explicit. `platform dev down` stops services without deleting data; destructive reset uses a separate command with an unmistakable name such as `platform dev reset-local-data`.

## LiteLLM Gateway Role

LiteLLM owns:

- provider-specific API keys and upstream provider configuration
- model aliases such as `support.fast`, `support.cheap`, and `analysis.strong`
- OpenAI-compatible API endpoint for local apps
- virtual keys for prototypes, teams, and local users
- spend tracking by key, user, team, and model alias
- budgets and rate limits
- routing, fallback, and load balancing where configured
- Prometheus metrics through its `/metrics` endpoint
- gateway admin UI
- MLflow callback/autolog integration where useful

The platform owns:

- prototype registry and owner metadata
- mapping a prototype to a LiteLLM model alias and virtual key
- local policy defaults and future promotion metadata
- user/session context and `@requires_auth`
- connector registry and authorization wrappers
- workflow, audit, feedback, and evaluation records in Supabase
- dashboard definitions and business metrics
- handoff checks for later team hardening

LiteLLM aliases may point to different upstream providers during local development. The platform contract is the alias and policy layer, not a hard-coded provider SDK in prototype code.

## Trust Boundaries

Even in local mode, the platform must make clear which values are trusted and which values are only user input.

| Boundary | Trust rule |
|---|---|
| Browser and Streamlit session | Untrusted for secrets, provider keys, Supabase service keys, connector credentials, risk level, policy decisions, and write execution. |
| Testbench local user selector | Trusted only as a local dev identity source after the Platform API validates the selected seeded identity. It is not production authentication. |
| Prototype code | Trusted to define business behavior, but not trusted to self-authorize model aliases, connector access, writes, or audit status. |
| `platform_sdk` context | Carries run, actor, prototype, trace, and environment context generated by the Platform API. Caller-supplied overrides are rejected or ignored. |
| Platform API | Local control point for registry state, run creation, policy checks, connector execution, proposed actions, feedback, eval summaries, and dashboard read models. |
| LiteLLM proxy | Network boundary for upstream model calls, virtual keys, spend, budget/rate-limit checks, provider request IDs, and gateway metrics. |
| Supabase | Source of truth for local workflow, audit, registry, identities, permissions, and dashboard facts. |
| MLflow | AI behavior evidence store. It is never the source of truth for run state, authorization, review decisions, or audit outcomes. |

The Platform API creates the canonical `prototype_run_id` and `trace_id` for each chat or evaluation item. The SDK may read that context, but prototype code must not be able to forge it into an accepted run record.

## SDK Surface

Milestone 1 exposes this minimal `platform_sdk`:

```python
PlatformDeps
platform_model(alias: str)
requires_auth(callable)
current_user()
get_database(name: str, *, ctx=None)
get_service(name: str, *, ctx=None)
register_prototype(metadata)
emit_event(event)
record_feedback(feedback)
```

The SDK must be boring, explicit, and hard to misuse. It hides infrastructure wiring, not platform decisions.

### `PlatformDeps`

`PlatformDeps` is the runtime dependency object passed into Pydantic AI runs.

Required fields:

- `prototype_run_id`
- `trace_id`
- `prototype_namespace`
- `prototype_version_id`
- `environment`
- `actor_id`
- `session_id`
- `model_alias`
- `permission_snapshot_id`

Optional fields:

- `mlflow_run_id`
- `litellm_virtual_key_id`
- `request_timeout_ms`
- `redaction_policy_snapshot`

Rules:

- The Platform API creates `PlatformDeps`; builders do not instantiate it manually in normal testbench use.
- The SDK uses `PlatformDeps` plus Pydantic AI `RunContext` for tool access, auth checks, metadata, and correlation.
- Missing context inside a model call, tool call, feedback event, or proposed action is a platform error, not a best-effort anonymous event.
- Tests may construct `PlatformDeps` through a dedicated test helper so SDK behavior can be verified without the full stack.

### `platform_model(alias)`

Returns a Pydantic AI model object configured to call the local LiteLLM proxy through an OpenAI-compatible provider.

Inputs:

- `alias`: platform model alias such as `support.fast`

Behavior:

- resolves alias from `prototype.yaml`, local config, or the Supabase registry
- uses `LITELLM_PROXY_URL` and a prototype-scoped LiteLLM virtual key
- uses an explicit Pydantic AI model/provider path for OpenAI-compatible or LiteLLM-compatible APIs rather than relying on ambiguous global defaults
- never exposes upstream provider keys to prototype code
- attaches prototype namespace, run ID, trace ID, user, and environment metadata to Pydantic AI run metadata and LiteLLM request metadata when those APIs accept metadata fields
- fails closed when the alias is unknown, disabled, or not allowed for the prototype
- records a `model_calls` row and audit event for attempted, successful, failed, and denied model calls
- stores LiteLLM key IDs, aliases, and request IDs only; virtual key values and upstream provider keys are never stored in Supabase

### `@requires_auth`

Wraps prototype entrypoints and tools that need a user context.

Local behavior:

- accepts a local dev identity from the testbench session
- checks prototype-local permissions from Supabase seed data
- records denied access as an audit event
- makes the active user available through `current_user()`
- fails with `AUTH_REQUIRED` when no valid `PlatformDeps` or actor context exists
- fails with `AUTH_DENIED` when the actor exists but lacks the local permission for the route, tool, connector, or proposed action
- must work on Pydantic AI tool functions that receive `RunContext[PlatformDeps]`

Future behavior:

- maps to stronger identity and RBAC without changing prototype code

### `get_database(name)`

Returns an async context manager for managed data sources.

Milestone 1 connectors:

- `prototype-store`: local Supabase tables for workflow state
- `support-kb`: local vector-search stub backed by Supabase/Postgres tables

Connector rules:

- connector names must be declared in `prototype.yaml`
- access must create `tool_calls` or connector access records
- connector output must be size-limited, serializable, and redacted before persistence
- unavailable connectors return structured errors rather than leaking implementation exceptions
- connector calls require `PlatformDeps` context and use the access tuple `actor + prototype + environment + connector + action + risk level`
- unknown connector names, undeclared connector actions, and unsupported output types fail closed

### `get_service(name)`

Returns an async context manager for external systems.

Milestone 1 connectors:

- `jira`: local fake ticket service that records proposed writes
- `slack`: local fake notification service

Write-style services default to proposed-action records rather than direct external execution. A local reviewer may confirm or reject the proposed action in the testbench, but no real external write occurs in Milestone 1.

Confirmation or rejection changes only local `service_actions` state and audit records. In MVP 1, there is no code path that sends a confirmed proposed action to Jira, Slack, or another external business system.

### `register_prototype(metadata)`

Registers or refreshes prototype metadata in Supabase.

Behavior:

- validates `prototype.yaml`
- creates or updates the prototype registry record
- records the current file hash or version fingerprint
- ensures model aliases and connector declarations exist
- creates a local LiteLLM virtual key when auto-provisioning is enabled; otherwise verifies that a seeded prototype key reference exists
- runs prototype import in a dry-run registration mode that must not execute model calls, connector calls, service actions, or arbitrary startup writes
- rejects duplicate namespaces, invalid namespace patterns, unknown risk levels, unknown connector modes, missing owner metadata, and promotion targets outside the local-only handoff vocabulary

### `emit_event(event)` And `record_feedback(feedback)`

These APIs let prototype code emit business or workflow events without importing Supabase, MLflow, or metrics clients.

Rules:

- events must include the current run ID when one exists
- unknown event types are accepted only as local custom events and must not masquerade as platform audit events
- feedback is stored in Supabase first and may be linked to MLflow evaluation evidence
- event payloads must pass redaction before being persisted or rendered in the testbench
- feedback linked to evaluation candidates must preserve the source run, message, actor, prototype version, and trace references

## Prototype Layout

Each prototype lives under `prototypes/<prototype_name>/`.

```text
prototypes/support_agent/
  prototype.py
  prototype.yaml
  evals/
    cases.yaml
  README.md
```

`prototype.py` contains the business-builder code. `prototype.yaml` contains platform metadata:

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

The platform testbench discovers prototypes by scanning registered `prototypes/*/prototype.yaml` records and importing `prototype.py` through the Platform API registration/runtime path.

Prototype names are filesystem-local. Prototype namespaces are stable platform identifiers and must use a three-part pattern:

```text
domain.workflow.asset
```

For local examples, `support.local.support_agent` is acceptable. Team-hardened prototypes must use a business domain and workflow name.

### Prototype Metadata Contract

`prototype.yaml` is the local governance manifest. Registration must validate it before importing or running prototype code.

Required fields:

- `name`
- `namespace`
- `display_name`
- `owner`
- `environment`
- `model_alias`
- `risk_level`
- `data_classification`
- `auth_required`
- `tools`
- `evaluation`
- `dashboard`
- `promotion`

Validation rules:

- `name` must match the prototype directory name and use lowercase letters, numbers, and underscores.
- `namespace` must be globally unique in local Supabase and follow `domain.workflow.asset`.
- `environment` is `dev` for MVP 1. Any other value is rejected by the local prototype spec.
- `risk_level` is one of `low`, `medium`, or `high`; MVP 1 may run high-risk prototypes only with fake data and no external writes.
- `model_alias` must exist in the local LiteLLM/platform model route seed data.
- `tools[*].mode` must be one of `read`, `proposed_write`, or `local_custom_event`.
- Write-like tools must use `proposed_write`; `write` and `execute_external_write` are invalid in MVP 1.
- `promotion.target` must be `local_only`, `team_hardening_candidate`, or `ready_for_uat_spec`.
- `ready_for_uat_spec` means "ready to write the next spec", not "ready for UAT execution".
- Unknown top-level fields are allowed only under `extensions` so builder-specific metadata does not collide with platform governance fields.

## Quick Test Chat UI

The first UI is a central Streamlit prototype testbench.

Required capabilities:

- select a registered prototype
- choose a local dev user
- send chat messages
- display model response
- show tool calls and tool results
- show proposed write actions and reviewer decisions
- show LiteLLM model alias and virtual key metadata
- show workflow run ID and MLflow trace/run link
- collect thumbs up/down and free-text feedback
- mark a chat as an evaluation candidate
- show quick run health: latency, error, token count, and cost if available

The testbench is not the production app UI. Its job is to help builders test fast and create evidence for hardening.

Testbench safety rules:

- The browser receives only redacted display payloads and public local identifiers.
- The browser never receives LiteLLM virtual key values, upstream provider keys, Supabase service keys, connector credentials, or raw `.env` values.
- The selected local dev user is submitted to the Platform API and revalidated on every run.
- Proposed actions are displayed with target service, action, redacted payload, expected effect, run ID, trace ID, actor, and status.
- Action confirmation/rejection records reviewer identity and reason locally, but does not execute external writes in MVP 1.
- Tool results must be collapsible and size-limited so large outputs cannot degrade the UI or accidentally expose full raw payloads.

## Run Flow

### Prototype Registration

1. Builder creates `prototype.py` and `prototype.yaml`.
2. `platform prototype register <name>` validates metadata before importing prototype code.
3. The registration process computes a version fingerprint from `prototype.yaml`, `prototype.py`, eval cases, and declared config files.
4. The prototype is imported in a dry-run registration mode that disables model calls, connector calls, and service actions.
5. The Platform API upserts `prototypes`, `prototype_versions`, declared tools, evaluation settings, and dashboard defaults idempotently.
6. The LiteLLM alias and virtual-key mapping is verified or provisioned through the configured local flow.
7. A registration audit event is recorded with prototype namespace, version fingerprint, actor, validation status, and any warnings.
8. Registration fails closed when metadata is invalid, namespace conflicts exist, model alias is unknown, declared connector is unknown, eval pack is missing, or dry-run import causes side effects.

### Chat Execution

1. Testbench asks the Platform API to create a `prototype_run` for actor, prototype version, environment, model alias, and route.
2. The Platform API creates `prototype_run_id`, `trace_id`, and `PlatformDeps`.
3. The Platform API invokes the prototype entrypoint such as `run_chat(message, deps)`; prototype code does not create its own canonical run context.
4. The SDK resolves `platform_model(alias)` to the LiteLLM proxy and prototype virtual key.
5. Model calls flow through LiteLLM. Platform metadata is attached to every API-supported metadata field, and Supabase stores `model_calls` records linked to LiteLLM request IDs when LiteLLM returns them.
6. Tool and service calls go through SDK connectors and are recorded in Supabase with input/output snapshots redacted.
7. Write-style calls create `service_actions` in proposed state and return a structured proposed-action response to the model or caller.
8. MLflow receives trace or run evidence. Supabase stores MLflow references and does not depend on MLflow for current run state.
9. Testbench renders the assistant response, tool calls, proposed actions, feedback controls, run health, and trace/evidence links from Platform API read models.
10. Supabase remains the source of truth for run state, messages, tool calls, actions, feedback, and audit events.

### Evaluation Execution

1. `platform eval <prototype>` loads cases from `prototypes/<name>/evals/cases.yaml`.
2. Each case creates an evaluation run item and invokes the prototype through the same Platform API, SDK, LiteLLM, connector, redaction, and audit paths used by chat.
3. Results are stored in MLflow and summarized in Supabase.
4. Failures include structured reason codes so the testbench and dashboard can explain what broke.
5. Evaluation must not bypass local auth, connector policy, proposed-action behavior, or redaction rules for convenience.

### Correlation Contract

Every chat run, eval item, model call, tool call, proposed action, feedback event, and audit event must carry enough identifiers to reconstruct the local story.

Required correlation fields:

- `prototype_namespace`
- `prototype_version_id`
- `prototype_run_id`
- `trace_id`
- `environment`
- `actor_id`
- `session_id`
- `model_alias` where model-related
- `connector_name` and `connector_action` where connector-related
- `service_action_id` where proposed-write-related
- `mlflow_run_id` or `mlflow_trace_id` where MLflow evidence exists
- `litellm_request_id` or equivalent gateway request reference where available
- `audit_event_id` for state-changing operations

If an external system does not provide a request ID, the platform still records its own stable local request reference.

## Data Model

Supabase local starts with a normalized core plus JSON snapshots for evolving payloads.

Core tables:

- `prototypes`
- `prototype_versions`
- `prototype_model_routes`
- `prototype_tools`
- `prototype_permissions`
- `local_identities`
- `local_sessions`
- `prototype_runs`
- `chat_messages`
- `model_calls`
- `tool_calls`
- `service_actions`
- `service_action_decisions`
- `feedback_events`
- `evaluation_cases`
- `evaluation_runs`
- `audit_events`
- `dashboard_metrics`
- `handoff_bundles`

Typed columns should cover values the platform needs to query or enforce:

- prototype namespace and version
- environment
- actor ID
- run ID
- trace ID
- model alias
- LiteLLM virtual key reference, never the key value
- connector name and action
- risk level
- action status
- evaluation status
- timestamps
- error code

JSON snapshots may store prototype metadata, redacted model metadata, tool inputs/outputs, evaluation result details, and dashboard-specific facts. Secrets and raw provider credentials must never be stored in Supabase, MLflow, audit metadata, dashboard metrics, or browser-visible state.

LiteLLM stores its own virtual-key and spend metadata in its configured database. Supabase stores platform-level references to LiteLLM aliases, virtual key IDs, and request IDs.

MLflow stores trace and evaluation artifacts. Supabase stores `mlflow_run_id`, `mlflow_trace_id`, and summary metrics for dashboard queries.

Required database guarantees for MVP 1:

- Unique prototype namespace.
- Unique prototype version fingerprint per prototype.
- Foreign keys from runs, calls, actions, feedback, evaluations, and handoff bundles back to prototype version where practical.
- Idempotent registration by prototype namespace and version fingerprint.
- Append-only audit events.
- Append-only run state transitions where transition records are introduced.
- Service action status constrained to `proposed`, `confirmed_local_only`, `rejected`, `expired`, or `failed`.
- Evaluation status constrained to `pending`, `running`, `passed`, `failed`, or `error`.
- Typed `error_code` field on failed run, model-call, tool-call, service-action, and evaluation records.
- No table stores raw LiteLLM virtual key values, upstream provider keys, Supabase service keys, or connector credentials.
- JSON snapshots include `schema_version` and `redaction_status` where they contain model, tool, feedback, evaluation, or action payloads.

The first migration must be small but enforce these invariants. Fields that are needed for policy, joins, dashboard counts, or debugging must be typed columns, not buried only in JSON.

## Evaluation

Every prototype gets an evaluation stub by default.

Milestone 1 evaluation flow:

1. Builder creates or accepts sample cases under `prototypes/<name>/evals/cases.yaml`.
2. Testbench chats can be marked as evaluation candidates.
3. `platform eval <prototype>` runs cases through the prototype via the SDK and LiteLLM.
4. Results are recorded in MLflow and summarized in Supabase.
5. Dashboard shows pass rate, latency, error rate, and feedback trend.

Default checks:

- response is non-empty
- tool calls complete or fail with structured errors
- auth-required routes and tools deny missing identity
- latency is below the prototype threshold
- expected keywords or structured fields are present where configured
- no known secret patterns appear in output or trace metadata
- proposed write actions are recorded and are not executed externally

Milestone 1 requires at least five sample cases for the starter `support_agent`. Later team hardening must raise the floor and add domain-specific expected outputs.

Evaluation hardening rules:

- The starter eval pack must include at least one happy-path chat, one retrieval case, one missing-auth denial case, one proposed-write case, and one structured-error case.
- Eval cases must declare whether model nondeterminism is allowed and which checks are hard failures.
- Eval output must produce a machine-readable summary with case count, pass count, fail count, error count, latency summary, and reason-code counts.
- A failed eval run must still persist enough Supabase and MLflow evidence to debug the failure.
- Eval candidate promotion from chat feedback remains local-only in MVP 1 and does not create a production dataset.
- Secret-pattern checks run over persisted display output, redacted trace metadata, and evaluation summaries.

## Observability And Monitoring

Observability has three layers:

1. **LiteLLM gateway metrics:** request count, latency, errors, spend, tokens, budget/rate-limit events, provider/model usage.
2. **Platform workflow metrics:** prototype runs, active local users, tool calls, auth denials, proposed writes, feedback, evaluation candidate count.
3. **Evaluation metrics:** pass rate, regression warnings, latency trend, human feedback trend.

Monitoring dashboards:

- LiteLLM operations dashboard in Grafana using Prometheus scrape data.
- Prototype health dashboard in Streamlit or Grafana from Supabase summary tables.
- Evaluation dashboard from Supabase summaries plus MLflow links.

Milestone 1 prefers simple dashboards over deep custom visualization.

Minimum observability acceptance:

- A single chat run can be followed from testbench run ID to Supabase run, model call, tool call, proposed action, audit events, LiteLLM request/metrics reference, and MLflow trace or run reference.
- LiteLLM metrics include request counts, failures, latency, tokens where available, model alias/requested model, and virtual-key or key-alias labels without exposing key values.
- Platform metrics include prototype run count, failed run count, tool-call count, auth denial count, proposed-action count, feedback count, and evaluation status count.
- Dashboard queries use Supabase typed fields and summary tables, not MLflow as the source of truth.
- Metrics and trace metadata use low-cardinality labels where possible and avoid raw prompt, response, tool payload, or secret values.

## Security And Governance Defaults

Local prototype speed does not mean unmanaged behavior.

Defaults:

- provider keys live only in `.env` or local secret storage, never in prototype code
- prototypes receive LiteLLM virtual keys, not upstream provider keys
- browser clients never receive upstream provider keys, Supabase service keys, or connector credentials
- `@requires_auth` is required for routes and tools that act on user or business data
- connector access is allowlisted by `prototype.yaml`
- write tools create proposed-action records by default
- external writes are disabled in Milestone 1
- audit events are emitted for registration, auth denial, model call, tool call, write proposal, feedback, and evaluation marking
- local Supabase data stays on the MacBook unless explicitly exported

The local access decision tuple is:

```text
actor + prototype + environment + resource + action + risk level
```

Milestone 1 may use seeded local identities and policy records. Unknown actors, unknown prototypes, unknown model aliases, and undeclared tools should fail closed.

Required local policy decisions:

| Decision | Fail-closed condition |
|---|---|
| Register prototype | Invalid manifest, duplicate namespace conflict, unknown model alias, unknown connector, missing eval pack, or dry-run import side effect. |
| Start chat run | Unknown actor, disabled prototype, inactive version, unsupported environment, unknown route, missing local permission, or missing model route. |
| Model call | Unknown alias, disabled alias, prototype not allowed to use alias, missing LiteLLM virtual-key reference, or missing run context. |
| Connector read | Unknown connector, undeclared connector, unsupported action, missing permission, missing run context, or output too large to serialize safely. |
| Proposed write | Connector not declared as `proposed_write`, missing auth, missing permission, unsupported action, or payload fails redaction/validation. |
| Feedback/eval marking | Unknown run, unknown message, actor mismatch without reviewer permission, or payload fails redaction. |
| Handoff generation | Missing owner metadata, missing eval summary, missing audit coverage, missing connector policy, or unresolved known-gap classification. |

Local redaction requirements:

- Redaction runs before persistence to Supabase, MLflow metadata, audit metadata, dashboard facts, and browser-visible payloads.
- The first implementation may use a conservative pattern-based redactor plus explicit field allowlists for known snapshots.
- Redaction failures fail the write path with a structured error unless the payload can be safely dropped.
- Redacted snapshots should preserve enough shape to debug behavior without storing secrets or raw credentials.

## Error Handling

Failures must be explicit and recoverable.

Required structured error classes:

- `CONFIGURATION_ERROR`: missing environment variable, invalid YAML, unknown alias, or unavailable connector.
- `AUTH_REQUIRED`: route or tool requires identity and none is present.
- `AUTH_DENIED`: identity exists but lacks local permission.
- `POLICY_DENIED`: local policy denied model, connector, action, feedback, eval marking, or handoff generation.
- `MODEL_GATEWAY_ERROR`: LiteLLM call failed or returned an unsupported response.
- `CONNECTOR_ERROR`: managed connector failed.
- `PROPOSED_ACTION_REQUIRED`: write-like action was captured but not executed.
- `EVALUATION_FAILED`: evaluation case failed with a known check failure.
- `REDACTION_FAILED`: payload could not be redacted safely enough for persistence or display.
- `TRACE_LINK_ERROR`: MLflow or LiteLLM evidence could not be linked, while Supabase run state remains authoritative.

Errors must be visible in the testbench, persisted on the run, and summarized in dashboard metrics. Sensitive payloads must be redacted before persistence.

Structured errors must include:

- stable `error_code`
- human-readable local message
- retryability flag
- affected component
- prototype namespace where available
- run ID and trace ID where available
- audit event ID where an audit record was written
- redacted detail payload

The testbench must show recovery guidance for common local failures, such as missing `.env`, stopped Docker runtime, Supabase not started, LiteLLM unavailable, unknown model alias, missing provider key, or occupied ports.

## Local Commands

The intended command surface:

```bash
platform dev up
platform dev down
platform dev status
platform dev doctor
platform prototype new support_agent
platform prototype register support_agent
platform prototype list
platform prototype chat support_agent
platform eval support_agent
platform dashboard
platform handoff support_agent
```

The first implementation may expose these as `make` targets or Python module commands before building a polished CLI.

## Repository Mapping

```text
platform_sdk/                         # Builder-facing SDK
prototypes/                           # Business-builder prototypes
apps/testbench/                       # Central chat UI
apps/api/                             # Platform API
apps/cli/                             # Local command surface if not packaged directly in platform_sdk
services/litellm/                     # LiteLLM config, compose, seed keys
services/supabase/                    # Local migrations and seed data
services/mlflow/                      # MLflow config and eval helpers
services/monitoring/                  # Prometheus/Grafana config
dashboards/                           # Dashboard definitions
tests/                                # SDK, stack, and prototype tests
docs/design/                          # Active design specs for the rebuild
docs/archive/2026-05-29-legacy-code/  # Previous implementation
docs/archive/2026-05-29-legacy-specs/ # Previous Claude-first spec set
```

## Milestones

### Milestone 1: Local Stack Boots

Acceptance:

- `platform dev doctor` reports prerequisites, required ports, local env status, and remediation for missing dependencies.
- `platform dev up` starts LiteLLM proxy, LiteLLM Postgres, Supabase local stack, MLflow, Prometheus, Grafana, Platform API, and Streamlit testbench.
- `platform dev status` shows each service as `healthy`, `starting`, `degraded`, or `unavailable`.
- LiteLLM has a working local Postgres metadata store and at least one seeded model alias such as `support.fast`.
- Supabase migrations and seed data create the starter prototype, local identities, local permissions, connector definitions, and eval cases.
- MLflow UI is reachable and can receive a local trace or run artifact.
- Prometheus scrapes LiteLLM metrics without exposing the metrics endpoint publicly beyond localhost.
- Streamlit testbench launches and can call Platform API health/read endpoints.
- `.env.example` documents required local variables and clearly marks secrets as local-only.
- No browser-visible endpoint returns upstream provider keys, LiteLLM virtual key values, Supabase service keys, or connector credentials.

### Milestone 2: SDK Prototype Runs

Acceptance:

- `platform prototype register support_agent` validates `prototype.yaml`, dry-runs import without side effects, creates a prototype version, verifies the model alias, and records an audit event.
- `platform_model("support.fast")` returns a Pydantic AI-compatible model configured for the local LiteLLM proxy and prototype virtual key.
- The sample prototype can be selected in the testbench and invoked through the Platform API/testbench route, not through a prototype-owned HTTP route.
- Chat messages create Supabase `prototype_runs`, `chat_messages`, `model_calls`, and `audit_events` records with shared run ID and trace ID.
- LiteLLM usage is visible through gateway metrics/admin UI and linked by request/key reference where available.
- MLflow receives a trace or run reference linked from Supabase.
- Sample prototype code contains no direct upstream provider SDK call and no upstream provider key usage.
- Unknown model alias, missing run context, disabled prototype, and unknown actor test cases fail closed with structured errors.

### Milestone 3: Tools, Auth, And Feedback

Acceptance:

- `@requires_auth` works on Pydantic AI tool functions receiving `RunContext[PlatformDeps]`.
- Missing identity returns `AUTH_REQUIRED`; known identity without permission returns `AUTH_DENIED`; both persist audit events.
- `get_database("support-kb")` returns size-limited search results and records a redacted `tool_calls` row.
- Unknown or undeclared connectors fail closed with `POLICY_DENIED` or `CONFIGURATION_ERROR`.
- `get_service("jira")` records proposed ticket actions in `service_actions` without real external writes.
- Proposed actions can be confirmed or rejected locally, creating `service_action_decisions` and audit events while still performing no external write.
- Tool calls, tool results, proposed actions, action decisions, and structured errors are visible in the chat UI.
- Feedback can be recorded, redacted, linked to the source run/message/trace, and marked as an evaluation candidate.

### Milestone 4: Evaluation And Dashboards

Acceptance:

- `platform eval support_agent` runs at least five default cases through the same Platform API, SDK, LiteLLM, connector, auth, redaction, and audit paths as chat.
- Eval pack includes happy path, retrieval, missing-auth denial, proposed-write, and structured-error cases.
- Evaluation summary is stored in Supabase with pass/fail/error counts, latency summary, and reason-code counts.
- MLflow stores detailed evaluation evidence or trace references, with Supabase retaining authoritative run/eval state.
- Dashboard shows prototype usage, latency, errors, feedback, proposed writes, action decisions, auth denials, and evaluation pass rate.
- One sample run can be followed from dashboard to Supabase records and MLflow/LiteLLM evidence references.

### Milestone 5: Hardening Handoff

Acceptance:

- `platform handoff support_agent` generates a local handoff bundle from Supabase, prototype files, eval summaries, audit records, and MLflow/LiteLLM references.
- The bundle includes prototype metadata, owner, risk notes, model alias, LiteLLM key reference, connector policy, eval pack summary, sample traces, audit coverage, dashboard metrics, and known gaps.
- The bundle explicitly says whether the prototype is `local_only`, `team_hardening_candidate`, or `ready_for_uat_spec`.
- `team_hardening_candidate` requires at least one successful chat run, one eval run, owner metadata, connector policy, proposed-action evidence, feedback evidence, and audit coverage.
- `ready_for_uat_spec` means the local evidence is sufficient to draft a later UAT spec. It does not permit UAT execution.
- No handoff state is treated as UAT approval, production approval, or permission to execute real external writes.

## Explicit Non-Goals For This Design

- Production SSO integration.
- Production release gates.
- Production write actions.
- Multi-tenant enterprise portal.
- Full MCP marketplace.
- Real Jira/Slack writes.
- Full document-review app rebuild.
- Kubernetes deployment.
- Advanced A/B testing or canary release.
- Recreating the archived Claude-first spec set.
- Remote shared environments.
- Production CI/CD gates.
- Production incident response or rollback process.
- Enterprise identity lifecycle management.
- Formal regulated-data approval.

These remain later concerns once the local prototype experience is working.

## Implementation Defaults

1. LiteLLM uses a separate local Postgres container for gateway metadata.
2. Supabase runs through the Supabase CLI/Docker local stack and owns platform application data.
3. The first prototype template is `support_agent` because it matches the target SDK example and exercises chat, retrieval, auth, evaluation, and proposed write actions.
4. `platform dev up` orchestrates both Supabase CLI startup and Docker Compose services for LiteLLM, LiteLLM Postgres, MLflow, Prometheus, Grafana, Platform API, and Streamlit.
5. Evaluation starts with a minimal local runner that writes Supabase summaries and MLflow evidence. Pydantic Evals can be added after the SDK and testbench contracts are stable.
6. The Platform API is FastAPI. The first UI is Streamlit. Both should stay thin enough that SDK and storage contracts remain testable without UI automation.
7. The first builder path optimizes for a single-user local MacBook workflow. Multi-user and shared-team hosting are deliberately deferred.
8. The first connector implementation favors deterministic fake services and local fixtures over real enterprise system integration.
9. The first dashboard favors simple read models and explicit links to source evidence over complex visualization.
10. The first handoff bundle is a local artifact generated from source files and Supabase/MLflow/LiteLLM references. It is not a deployment package.

## Verification Strategy

The spec is not hardened unless acceptance can fail in tests or local checks.

Required verification layers:

- Unit tests for `prototype.yaml` validation, namespace validation, error classes, redaction, auth decisions, connector policy decisions, and handoff status classification.
- SDK contract tests for `platform_model`, `requires_auth`, `current_user`, `get_database`, `get_service`, `emit_event`, and `record_feedback` using test-created `PlatformDeps`.
- API tests for registration, run creation, feedback, eval marking, action decision, dashboard read models, and structured error responses.
- Storage tests for migrations, seed data, idempotent registration, required constraints, redaction fields, and audit append behavior.
- Connector tests for `support-kb`, fake `jira`, and fake `slack`, including unknown connector and oversized output failures.
- Evaluation tests proving the five starter cases run through the same path as chat.
- One local smoke test that starts the stack or a documented service subset and proves `register -> chat -> proposed action -> feedback -> eval -> dashboard summary -> handoff`.

The first implementation may mark full-stack smoke tests as local/integration tests so they are not required for every fast unit test run. The canonical MVP is not accepted until the smoke path has been run successfully on a local machine.

## References

- LiteLLM proxy Docker/Postgres deployment: https://docs.litellm.ai/docs/proxy/deploy
- LiteLLM virtual keys: https://docs.litellm.ai/docs/proxy/virtual_keys
- LiteLLM budgets and rate limits: https://docs.litellm.ai/docs/proxy/users
- LiteLLM Prometheus metrics: https://docs.litellm.ai/docs/proxy/prometheus
- LiteLLM MLflow integration: https://docs.litellm.ai/docs/observability/mlflow
- LiteLLM Admin UI: https://docs.litellm.ai/docs/proxy/ui
- Pydantic AI OpenAI-compatible providers: https://pydantic.dev/docs/ai/models/openai/
- Supabase local development: https://supabase.com/docs/guides/local-development
- Supabase self-hosting: https://supabase.com/docs/guides/self-hosting
