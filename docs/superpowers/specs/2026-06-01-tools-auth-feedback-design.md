# Tools, Auth, And Feedback Design

**Date:** 2026-06-01
**Status:** Approved design for Milestone 3 planning
**Parent design:** `docs/design/2026-05-29-local-prototype-platform-design.md`
**Predecessor design:** `docs/superpowers/specs/2026-05-30-sdk-prototype-runs-design.md`

## Goal

Milestone 3 turns the Milestone 2 run spine into a governed local workflow loop. A builder should be able to open the testbench as a chat playground, select the starter `support_agent`, send an input, receive the workflow response, and inspect the local evidence created by auth checks, declared connector calls, fake proposed writes, feedback, and evaluation-candidate marking.

This milestone keeps all business writes local-only. Jira and Slack integrations are deterministic fake services that create proposed-action or local-event records. No code path performs a real external write.

## Scope

In scope:

- `@requires_auth` for platform entrypoints and Pydantic AI tools that receive `RunContext[PlatformDeps]`.
- `current_user()`, `get_database()`, `get_service()`, and `record_feedback()` SDK functions.
- Declared-tool policy checks against registered `prototype_tools`, not broad connector access.
- `support-kb` read connector with size-limited, redacted search results.
- Fake Jira proposed-write service that records local `service_actions`.
- Fake Slack local event service with no external delivery.
- Proposed-action decision API for local confirm/reject decisions.
- Feedback and evaluation-candidate API routes.
- Expanded run read model with tool calls, proposed actions, decisions, and feedback.
- Streamlit testbench as a chat playground that sends input and displays the workflow response first, with governance evidence as run details.
- Redaction before persistence and before browser-visible display for all new payloads.

Out of scope:

- Real Jira or Slack writes.
- Production identity, SSO, or shared-team authorization.
- Evaluation runner execution. Milestone 3 may mark candidates, but `platform eval` remains Milestone 4.
- Full dashboard and handoff bundle generation.
- Vector database infrastructure. The first `support-kb` search uses deterministic seeded `support_kb_documents` rows.

## Design Choice

Use a platform-mediated SDK runtime.

`RunService` continues to create canonical `PlatformDeps`, then enters both `platform_context(deps)` and a new SDK runtime context backed by API-owned services. Builder code calls the small SDK surface, while the Platform API process retains ownership of Supabase credentials, declared-tool policy checks, redaction, audit events, connector persistence, proposed-action state, and feedback records.

This is preferred over a direct SDK Supabase client because builder code should not know storage details or hold service-role credentials. It is also preferred over SDK-to-API HTTP callbacks for Milestone 3 because tool calls already execute inside the Platform API runtime path, so an in-process adapter is simpler and easier to test.

## Architecture

Milestone 3 adds these bounded pieces:

1. **SDK runtime context in `platform_sdk`**
   - Holds the active `PlatformDeps`.
   - Holds a runtime adapter installed by `RunService`.
   - Exposes builder-facing wrappers: `requires_auth`, `current_user`, `get_database`, `get_service`, and `record_feedback`.

2. **Runtime adapter in the Platform API layer**
   - Checks auth and permissions.
   - Checks connector access against registered declared tools.
   - Executes local fake connectors.
   - Persists tool calls, service actions, decisions, feedback, and audits.
   - Redacts all payloads before returning display-safe data.

3. **Storage extensions in `SupabasePlatformStore`**
   - New insert/read/update helpers for tool calls, service actions, action decisions, feedback events, and support KB rows.
   - Run read helpers that return only redacted display records.

4. **Testbench chat playground in `apps/testbench`**
   - Lists registered prototypes.
   - Lets the builder select a local user.
   - Sends chat input through Platform API routes.
   - Shows the workflow response as the main chat answer.
   - Shows tool/action/feedback/eval-candidate evidence in secondary details.

The API remains the local control point. Prototype code still exposes `run_chat(message, deps)`, not a web server.

## Supabase Schema

Add a new migration, `0003_tools_auth_feedback.sql`.

### `tool_calls`

Records managed connector/tool access.

Required fields:

- `tool_call_id`
- `prototype_run_id`
- `prototype_name`
- `prototype_namespace`
- `prototype_version_id`
- `actor_id`
- `trace_id`
- `environment`
- `connector_name`
- `connector_action`
- `tool_name`
- `tool_mode`
- `status`
- `error_code`
- `input_snapshot`
- `output_snapshot`
- `started_at`
- `completed_at`

Status values: `attempted`, `succeeded`, `failed`, `denied`.

`input_snapshot` and `output_snapshot` must include `schema_version` and `redaction_status`.

### `service_actions`

Records fake proposed writes.

Required fields:

- `service_action_id`
- `prototype_run_id`
- `prototype_name`
- `prototype_namespace`
- `prototype_version_id`
- `actor_id`
- `trace_id`
- `environment`
- `connector_name`
- `connector_action`
- `tool_call_id`
- `status`
- `action_summary`
- `payload_snapshot`
- `created_at`
- `decided_at`

Status values: `proposed`, `confirmed_local_only`, `rejected`, `expired`, `failed`.

Jira `create_ticket` records start in `proposed`. Confirming an action updates only local state to `confirmed_local_only`; it never sends a Jira request. Slack local custom events do not create `service_actions` records in Milestone 3.

### `service_action_decisions`

Records local reviewer decisions.

Required fields:

- `service_action_decision_id`
- `service_action_id`
- `reviewer_actor_id`
- `decision`
- `reason_redacted`
- `metadata_snapshot`
- `audit_event_id`
- `created_at`

Decision values: `confirm_local_only`, `reject`.

### `feedback_events`

Records thumbs/free-text feedback and evaluation-candidate marking.

Required fields:

- `feedback_event_id`
- `prototype_run_id`
- `prototype_name`
- `prototype_namespace`
- `prototype_version_id`
- `actor_id`
- `trace_id`
- `environment`
- `message_id`
- `rating`
- `comment_redacted`
- `is_eval_candidate`
- `metadata_snapshot`
- `created_at`

`rating` may be `thumbs_up`, `thumbs_down`, or `neutral`.

### `support_kb_documents`

Seeds deterministic local knowledge-base rows for `support-kb.search`.

Required fields:

- `document_id`
- `title`
- `body`
- `tags`
- `enabled`
- `created_at`

The first search implementation may use lexical matching over this table. Vector infrastructure is not required for Milestone 3.

## Auth Contract

`@requires_auth` must work for two shapes:

```python
@requires_auth
async def run_chat(message: str, deps: PlatformDeps) -> str: ...
```

```python
@agent.tool
@requires_auth
async def create_ticket(ctx: RunContext[PlatformDeps], issue: str, priority: str) -> dict: ...
```

The decorator extracts deps from:

- a `PlatformDeps` positional or keyword argument
- `RunContext[PlatformDeps].deps`
- the active `platform_context()` when available

Behavior:

- Missing deps or missing actor returns `AUTH_REQUIRED`.
- Unknown actor or missing permission returns `AUTH_DENIED`.
- Denials persist audit events when the runtime adapter is available.
- Entrypoints default to permission `chat`.
- Tool auth checks run before the service operation.
- The active user returned by `current_user()` is a small redacted identity object, not a raw Supabase row.

The first permission set can remain seeded and simple:

- `chat` for entrypoint execution
- `review_action` for action decisions
- connector permissions derived from declared tool policy plus the actor's prototype access

## Declared-Tool Policy

Connector access is allowed only when all conditions pass:

- Active run context exists.
- Connector exists and is enabled.
- The active prototype version declares the exact `connector_name`, `connector_action`, and mode in `prototype_tools`.
- The declared connector kind matches the SDK accessor: database connectors through `get_database`, service connectors through `get_service`.
- The requested operation mode matches the connector behavior: `read`, `proposed_write`, or `local_custom_event`.
- Actor has the required local prototype permission.
- Input can be redacted and serialized safely.

Failure behavior:

- Unknown connector: `CONFIGURATION_ERROR`.
- Enabled connector but undeclared action: `POLICY_DENIED`.
- Wrong mode for operation: `POLICY_DENIED`.
- Oversized or unserializable payload: `CONNECTOR_ERROR` or `REDACTION_FAILED`, depending on whether redaction can safely drop the payload.

Every denial writes an audit event when a run context is available.

## SDK Connector Behavior

### `get_database("support-kb", ctx=ctx)`

Returns an async context manager exposing:

```python
await db.vector_search(query, limit=5)
```

Milestone 3 behavior:

- Checks declared policy for `support-kb.search`.
- Limits `limit` to a maximum of 5 results in Milestone 3.
- Searches seeded local KB rows.
- Returns a list of redacted result dicts or strings.
- Persists a `tool_calls` row with redacted query and output summary.
- Fails closed for unknown or undeclared database connectors.

### `get_service("jira", ctx=ctx)`

Returns an async context manager exposing:

```python
await jira.create_issue(issue, priority)
```

Milestone 3 behavior:

- Requires auth.
- Checks declared policy for `jira.create_ticket` with mode `proposed_write`.
- Persists a `tool_calls` row.
- Persists a `service_actions` row in `proposed` status.
- Returns a structured proposed-action response with `service_action_id`, status, target service, action, and redacted summary.
- Performs no external write.

### `get_service("slack", ctx=ctx)`

Returns an async context manager exposing a fake local notification method such as:

```python
await slack.notify(channel, message)
```

Milestone 3 behavior:

- Checks declared policy for `slack.notify`.
- Persists a `tool_calls` row.
- Persists an audit event with event type `connector.slack.local_event`.
- Requires manifest mode `local_custom_event`.
- Performs no external delivery.

### `record_feedback(feedback)`

Records feedback through the runtime adapter when called from prototype/runtime code. The API feedback routes use the same service path so SDK and HTTP behavior stay consistent.

## Starter Prototype

Update `prototypes/support_agent/prototype.py` to exercise the milestone:

- Decorate `run_chat` with `@requires_auth`.
- Add `search_knowledge_base(ctx, query)` as a Pydantic AI tool.
- Add `create_ticket(ctx, issue, priority)` as a Pydantic AI tool decorated with `@requires_auth`.
- Keep all model calls routed through `platform_model("support.fast")`.
- Do not import Supabase, Jira, Slack, provider SDKs, or secrets in prototype code.

Update `prototype.yaml` if needed so declared tools include:

- `support-kb.search`, `kind: database`, `mode: read`
- `jira.create_ticket`, `kind: service`, `mode: proposed_write`
- `slack.notify`, `kind: service`, `mode: local_custom_event`

## API Contracts

### `POST /service-actions/{action_id}/decisions`

Request:

- `reviewer_actor_id`
- `decision`: `confirm_local_only` or `reject`
- optional `reason`

Behavior:

- Validates action exists.
- Validates reviewer exists and has `review_action`.
- Confirms only from `proposed` state.
- Updates `service_actions.status`.
- Inserts `service_action_decisions`.
- Inserts an audit event.
- Performs no external write.

Response:

- `service_action_id`
- `service_action_decision_id`
- `status`
- `decision`
- `audit_event_id`

### `POST /runs/{run_id}/feedback`

Request:

- `actor_id`
- optional `message_id`
- `rating`
- optional `comment`
- optional `is_eval_candidate`

Behavior:

- Validates run exists.
- Validates actor is the run actor or has reviewer permission.
- Validates message belongs to the run when provided.
- Redacts comment and metadata.
- Inserts `feedback_events`.
- Inserts an audit event.

Response:

- `feedback_event_id`
- `prototype_run_id`
- `message_id`
- `rating`
- `is_eval_candidate`
- `audit_event_id`

### `POST /runs/{run_id}/eval-candidates`

Request:

- `actor_id`
- optional `message_id`
- optional `feedback_event_id`
- optional `reason`

Behavior:

- Marks an existing feedback event as an evaluation candidate, or creates a neutral feedback event with `is_eval_candidate=true`.
- Persists redacted reason metadata.
- Inserts an audit event.

Response:

- `feedback_event_id`
- `is_eval_candidate`
- `audit_event_id`

### `GET /runs/{run_id}`

Extends the Milestone 2 read model with:

- `tool_calls`
- `service_actions`
- `service_action_decisions`
- `feedback_events`

All returned payloads are redacted display records. No secret values, virtual key values, raw connector credentials, or raw `.env` values are returned.

## Chat Playground Testbench

The testbench becomes a builder-facing chat playground.

Primary flow:

1. Select a registered prototype.
2. Select a seeded local user.
3. Enter a message in a chat input.
4. Create a run if needed.
5. Send the message through `POST /runs/{run_id}/messages`.
6. Render the workflow response as the main assistant answer.

Secondary run details:

- run id, trace id, status, model alias
- structured errors and recovery hints
- tool calls and redacted tool results
- proposed actions with confirm/reject controls
- feedback form
- mark-as-eval-candidate control

The UI should keep governance evidence visible but secondary. The first screen should feel like a working local agent playground, not an operations dashboard.

## Redaction And Display Safety

Redaction runs before:

- Supabase persistence
- audit metadata persistence
- API responses
- Streamlit display
- feedback and eval-candidate records

The first implementation may use the existing pattern-based redactor plus explicit snapshot allowlists. New snapshots must preserve enough structure to debug local behavior while removing secrets and credential-looking strings.

Redaction failures fail closed with `REDACTION_FAILED` unless the payload can be safely dropped and replaced with a structured redaction-failed marker.

## Error Handling

Milestone 3 uses these structured error codes:

- `AUTH_REQUIRED`
- `AUTH_DENIED`
- `POLICY_DENIED`
- `CONFIGURATION_ERROR`
- `CONNECTOR_ERROR`
- `PROPOSED_ACTION_REQUIRED`
- `REDACTION_FAILED`
- existing model/run errors from Milestone 2

Errors must include run and trace identifiers when available. Failed connector and auth paths should persist audit events and, where appropriate, denied or failed `tool_calls` rows.

## Testing

Fast tests:

- `requires_auth` accepts entrypoint deps and Pydantic AI `RunContext[PlatformDeps]`.
- Missing deps returns `AUTH_REQUIRED`.
- Known actor without permission returns `AUTH_DENIED`.
- `current_user()` returns a redacted identity object.
- `get_database("support-kb")` enforces declared policy, limits output, redacts, and records a tool call through a fake adapter.
- `get_service("jira")` requires auth, records a proposed action, and does not execute externally.
- Unknown connector and undeclared connector action fail closed.
- Feedback payloads are redacted before persistence.

API tests:

- Action decision route confirms and rejects local actions.
- Action decision route rejects unknown reviewer or reviewer without permission.
- Feedback route records feedback linked to run/message/trace.
- Eval-candidate route marks existing feedback or creates candidate feedback.
- Run read model includes tool calls, proposed actions, decisions, feedback, and no secrets.

Storage and migration tests:

- New tables exist with required columns, constraints, and indexes.
- Service action status constraints prevent invalid state.
- Seed data includes support KB rows and expected connector declarations.
- Audit events are append-only.

Integration tests:

- Register `support_agent`.
- Create a run as `local_builder`.
- Execute a message that triggers KB search and/or fake Jira proposal.
- Read the run and verify messages, model call, tool call, proposed action, audit events, and redaction.
- Confirm or reject the proposed action locally and verify no external write path exists.
- Record feedback and mark an eval candidate.

UI tests can remain light in Milestone 3. The accepted behavior is primarily covered by SDK, service, API, and storage tests.

## Acceptance

Milestone 3 is complete when:

- `@requires_auth` works on platform entrypoints and Pydantic AI tool functions receiving `RunContext[PlatformDeps]`.
- Missing identity returns `AUTH_REQUIRED`; known identity without permission returns `AUTH_DENIED`; both persist audit events when run context exists.
- `get_database("support-kb")` returns size-limited search results and records a redacted `tool_calls` row.
- Unknown or undeclared connectors fail closed with `POLICY_DENIED` or `CONFIGURATION_ERROR`.
- `get_service("jira")` records proposed ticket actions in `service_actions` without real external writes.
- Fake Slack records local custom events through `tool_calls` and audit events without external delivery.
- Proposed actions can be confirmed or rejected locally, creating `service_action_decisions` and audit events while still performing no external write.
- `GET /runs/{run_id}` returns tool calls, tool results, proposed actions, action decisions, feedback, and audit identifiers using redacted display payloads.
- Feedback can be recorded, redacted, linked to source run/message/trace, and marked as an evaluation candidate.
- The Streamlit testbench works as a chat playground: a builder can select a prototype and user, send input, receive the workflow response, and inspect run evidence.

## Review Notes

This milestone deliberately stops before the evaluation runner and dashboard. Its job is to make local workflow side effects governed, observable, and reviewable while preserving the builder-friendly SDK shape.
