# SDK Prototype Runs Design

**Date:** 2026-05-30
**Status:** Approved design for Milestone 2 planning
**Parent design:** `docs/design/2026-05-29-local-prototype-platform-design.md`

## Goal

Milestone 2 makes the local platform capable of registering and invoking the starter `support_agent` prototype through the Platform API, with Supabase as the required source of truth for registration, run, message, model-call, and audit records.

This milestone intentionally requires live local Supabase for registration and run APIs. Pure logic may still be unit tested without Supabase, but the accepted API behavior writes to the local Supabase stack.

## Scope

In scope:

- Supabase core schema for prototypes, versions, runs, messages, model calls, audits, identities, permissions, and model routes.
- Manifest validation for `prototypes/<name>/prototype.yaml`.
- Deterministic prototype version fingerprinting.
- Idempotent registration of a prototype namespace and fingerprint.
- Dry-run prototype import that blocks model calls, connector calls, service actions, and startup writes.
- `platform_model("support.fast")` configured for LiteLLM proxy access through a prototype model route and virtual-key reference.
- API routes for prototype list/register, run creation, message execution, and run read model.
- CLI commands for `platform prototype list` and `platform prototype register support_agent` that call the same registration logic used by the API.

Out of scope for this milestone:

- `@requires_auth` enforcement on Pydantic AI tool functions.
- `get_database`, `get_service`, proposed Jira actions, feedback, evaluation runner, dashboards, and handoff bundles.
- Real external writes.
- Production authentication, shared environments, or deployment packaging.

## Design Choice

Use a Supabase-first implementation with a thin storage boundary.

The Platform API will write directly to live local Supabase through a focused repository layer. Route handlers stay thin and call services for validation, registration, run orchestration, audit writing, and read models. This gives Milestone 2 real local platform behavior while avoiding route handlers that mix HTTP shape, governance validation, persistence details, and prototype execution.

## Architecture

Milestone 2 adds four bounded layers:

1. **API routes in `apps/api`**
   - `GET /prototypes`
   - `POST /prototypes/{name}/register`
   - `POST /runs`
   - `POST /runs/{run_id}/messages`
   - `GET /runs/{run_id}`

2. **Platform services in `apps/api/services`**
   - Manifest validation.
   - Fingerprint calculation.
   - Dry-run prototype import.
   - Idempotent registration.
   - Run creation and message execution orchestration.
   - Audit event creation.
   - Structured error mapping.

3. **Supabase repository in `apps/api/storage`**
   - Requires live local `SUPABASE_URL` and a local service role key for write paths.
   - Encapsulates Supabase table names, row shapes, and upsert/query behavior.
   - Stores only LiteLLM virtual-key references, never virtual-key values or upstream provider keys.

4. **SDK runtime in `platform_sdk`**
   - `PlatformDeps` carries run, actor, prototype, version, route, session, trace, and environment context.
   - `platform_model(alias)` validates alias context and returns a Pydantic AI-compatible model configured for the LiteLLM proxy.
   - Structured platform errors are raised for missing context, unknown alias, disabled alias, or missing route data.

## Supabase Schema

The existing migration and seed data stay the base. Milestone 2 extends them with these core tables and constraints.

### Registry Tables

- `prototypes`
  - Keep `name`, `namespace`, `display_name`, `owner_actor_id`, `model_alias`, and `risk_level`.
  - Add typed status fields needed by run creation: `enabled`, `environment`, `data_classification`, `auth_required`, and nullable `active_version_id`.

- `prototype_versions`
  - Stable `prototype_version_id`.
  - `prototype_name`, `namespace`, `fingerprint`, `manifest_snapshot`, `source_snapshot`, `status`, `created_at`, `registered_at`.
  - Unique `(prototype_name, fingerprint)`.
  - Status constrained to `active`, `inactive`, or `registration_failed`.

- `prototype_model_routes`
  - `route_id`, `prototype_name`, `prototype_version_id`, `model_alias`, `litellm_virtual_key_ref`, `enabled`, `created_at`.
  - Foreign key to `model_aliases(alias)`.
  - Stores key references only. No key values.

- `prototype_tools`
  - Normalized declared tool records from the manifest.
  - `prototype_name`, `prototype_version_id`, `tool_name`, `tool_kind`, `tool_mode`, `connector_name`, `connector_action`.
  - Tool mode constrained to `read`, `proposed_write`, or `local_custom_event`.

### Runtime Tables

- `local_sessions`
  - `session_id`, `actor_id`, `environment`, `created_at`, `expires_at`.
  - Used by the API/testbench to correlate local chat sessions.

- `prototype_runs`
  - `prototype_run_id`, `trace_id`, `prototype_name`, `prototype_namespace`, `prototype_version_id`, `actor_id`, `session_id`, `environment`, `model_alias`, `route_id`, `status`, `error_code`, `mlflow_run_id`, `mlflow_trace_id`, `started_at`, `completed_at`.
  - Status constrained to `created`, `running`, `succeeded`, `failed`, or `cancelled`.

- `chat_messages`
  - `message_id`, `prototype_run_id`, `role`, `content_redacted`, `metadata_snapshot`, `status`, `error_code`, `created_at`.
  - Role constrained to `user`, `assistant`, `system`, or `tool`.

- `model_calls`
  - `model_call_id`, `prototype_run_id`, `prototype_version_id`, `actor_id`, `trace_id`, `model_alias`, `route_id`, `litellm_virtual_key_ref`, `litellm_request_id`, `status`, `error_code`, `request_metadata`, `response_metadata`, `started_at`, `completed_at`.
  - Status constrained to `attempted`, `succeeded`, `failed`, or `denied`.

- `audit_events`
  - Append-only events for registration, run creation, message execution, model-call attempts, model-call failures, and policy denials.
  - Required fields: `audit_event_id`, `event_type`, `prototype_name`, `prototype_namespace`, `prototype_version_id`, `prototype_run_id`, `actor_id`, `trace_id`, `environment`, `status`, `error_code`, `metadata_snapshot`, `created_at`.

Existing seeded `local_identities`, `prototype_permissions`, `model_aliases`, and connector tables remain required for run authorization and validation.

## Manifest Validation

Registration validates `prototype.yaml` before importing prototype code.

Required manifest fields:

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

Rules:

- `name` must match the prototype directory and `^[a-z0-9_]+$`.
- `namespace` must match `domain.workflow.asset` with three dot-separated lowercase parts.
- `environment` must be `dev`.
- `owner` must exist in `local_identities`.
- `model_alias` must exist and be enabled in `model_aliases`.
- `risk_level` must be `low`, `medium`, or `high`.
- Every `tools[*].name` must split into `connector.action`.
- Every connector must exist and be enabled in local seed data.
- `tools[*].mode` must be `read`, `proposed_write`, or `local_custom_event`.
- Write-like tools must use `proposed_write`; raw `write` modes are rejected.
- `evaluation.minimum_cases` must be at least 5 for `support_agent`.
- `promotion.target` must be `local_only`, `team_hardening_candidate`, or `ready_for_uat_spec`.
- Unknown top-level fields are rejected unless they live under `extensions`.

Validation failures return structured `CONFIGURATION_ERROR` responses and write an audit event when enough prototype context is available.

## Fingerprinting

The version fingerprint is deterministic and computed from:

- `prototype.yaml`
- `prototype.py`
- `evals/cases.yaml`
- Any manifest-declared config files once that manifest field is added

Inputs are canonicalized by relative path and bytes digest so the same content always produces the same fingerprint regardless of filesystem traversal order. Re-registering the same `(prototype_name, fingerprint)` returns the existing version record and writes a new registration audit event marked idempotent.

## Dry-Run Import

Registration imports `prototypes/<name>/prototype.py` with dry-run protection enabled:

- Set `PLATFORM_REGISTRATION_DRY_RUN=1` during import.
- Provide SDK guards so `platform_model`, connector access, service access, event emission, feedback recording, and write-style APIs raise a structured dry-run violation if executed at import time.
- Accept declarations and import-time object construction.
- Reject import-time model calls, connector calls, service actions, network writes, or platform persistence outside the registration service.

Dry-run violations fail registration with `CONFIGURATION_ERROR` and a specific local message explaining which side effect was attempted.

## API Contracts

### `GET /prototypes`

Returns registered prototypes with active version and route summary:

- `name`
- `namespace`
- `display_name`
- `owner`
- `environment`
- `risk_level`
- `enabled`
- `active_version_id`
- `fingerprint`
- `model_alias`
- `latest_registration_status`

No secret values are returned.

### `POST /prototypes/{name}/register`

Registers `prototypes/{name}`.

Response fields:

- `name`
- `namespace`
- `prototype_version_id`
- `fingerprint`
- `idempotent`
- `model_alias`
- `litellm_virtual_key_ref`
- `audit_event_id`
- `warnings`

Failures use structured errors and do not partially activate a version.

### `POST /runs`

Creates a run for a registered prototype and local actor.

Request fields:

- `prototype_name`
- `actor_id`
- optional `session_id`
- optional `prototype_version_id`

Checks:

- actor exists
- prototype exists and is enabled
- active or requested version exists
- environment is `dev`
- actor has `chat` permission
- enabled model route exists

Response fields:

- `prototype_run_id`
- `trace_id`
- `prototype_version_id`
- `session_id`
- `model_alias`
- `status`

### `POST /runs/{run_id}/messages`

Executes one user message against the prototype entrypoint.

Request fields:

- `message`

Behavior:

- Records an inbound `chat_messages` row.
- Builds `PlatformDeps` from the Supabase run and route records.
- Imports the active prototype module through the platform runtime path.
- Calls `run_chat(message, deps)` for the starter prototype.
- Records the assistant response as a redacted `chat_messages` row.
- Records at least an attempted `model_calls` row linked to the run, trace, version, alias, route, and LiteLLM virtual-key reference.
- Updates run status to `succeeded` or `failed`.
- Writes audit events for message execution and model-call status.

For Milestone 2, connector/tool execution records are not required. If the starter prototype cannot make a real model call because provider credentials are missing, the failure must be structured and persisted.

### `GET /runs/{run_id}`

Returns a redacted read model:

- run identifiers and status
- prototype name, namespace, and version
- actor and session ids
- trace id
- model alias and LiteLLM key reference
- messages
- model call references
- MLflow run and trace reference fields when present
- structured error state
- audit event ids

No upstream provider keys, LiteLLM key values, Supabase service keys, connector credentials, raw `.env` values, or unredacted payloads are returned.

## SDK Contract

`PlatformDeps` is the runtime dependency object passed to prototype code. Required fields:

- `prototype_run_id`
- `trace_id`
- `prototype_namespace`
- `prototype_version_id`
- `environment`
- `actor_id`
- `session_id`
- `model_alias`
- `permission_snapshot_id`
- `litellm_virtual_key_ref`

Optional fields:

- `mlflow_run_id`
- `mlflow_trace_id`
- `request_timeout_ms`
- `redaction_policy_snapshot`

`platform_model(alias)` must:

- Fail with `CONFIGURATION_ERROR` when `LITELLM_PROXY_URL` is missing.
- Fail with `POLICY_DENIED` or `CONFIGURATION_ERROR` when alias context is unknown, disabled, or not allowed for the prototype.
- Use the LiteLLM proxy URL, not an upstream provider base URL.
- Use a prototype virtual-key reference to resolve a local virtual key value without exposing it to prototype code or browser responses.
- Return a Pydantic AI-compatible model object for OpenAI-compatible LiteLLM access.
- Attach low-cardinality metadata where supported: prototype namespace, version id, run id, trace id, actor id, environment, and model alias.

Exact Pydantic AI provider construction can be hidden inside `platform_model` so future library changes do not affect prototype code.

## Structured Errors

Milestone 2 implements these error codes:

- `CONFIGURATION_ERROR`
- `AUTH_REQUIRED`
- `AUTH_DENIED`
- `POLICY_DENIED`
- `MODEL_GATEWAY_ERROR`
- `TRACE_LINK_ERROR`

Every structured error includes:

- stable `error_code`
- local message
- retryable flag
- component
- prototype namespace where available
- run id and trace id where available
- audit event id where an audit was written
- redacted details

API responses use consistent JSON error shapes. Failed runs also persist `error_code`.

## Testing

Use two verification layers.

Fast tests:

- Manifest validation rules.
- Namespace, name, risk, tool, promotion, and unknown-field validation.
- Fingerprint stability and change detection.
- Dry-run import guard behavior.
- SDK `PlatformDeps` and `platform_model` failure behavior.
- Structured error serialization.

Live local Supabase tests:

- Migration creates required tables and constraints.
- Seed data contains starter aliases, identities, permissions, connectors, and eval cases.
- `POST /prototypes/support_agent/register` creates a prototype version, route, tool declarations, and audit event.
- Re-registering unchanged `support_agent` is idempotent.
- `GET /prototypes` returns the active version and no secrets.
- `POST /runs` creates a run for `local_builder`.
- Unknown actor, disabled prototype, unknown model alias, and missing route fail closed.
- `POST /runs/{run_id}/messages` records inbound/outbound messages, model-call metadata, run status, and audit events.
- `GET /runs/{run_id}` returns the redacted read model and no secret values.

Live tests may be marked with a Supabase/integration marker so normal fast checks remain usable, but Milestone 2 is not accepted without running the live local Supabase path.

## Acceptance

Milestone 2 is complete when:

- `platform prototype register support_agent` validates `prototype.yaml`, dry-runs import without side effects, creates or reuses a version, verifies `support.fast`, and records an audit event in Supabase.
- `platform_model("support.fast")` returns a Pydantic AI-compatible model configured for the local LiteLLM proxy and prototype virtual-key route.
- The Platform API can list prototypes, register `support_agent`, create a run, execute a message, and return a run read model.
- Chat messages create Supabase `prototype_runs`, `chat_messages`, `model_calls`, and `audit_events` records sharing run id and trace id.
- LiteLLM request/key references are stored only as references; key values and upstream provider keys are never stored or returned.
- Sample prototype code contains no direct upstream provider SDK call and no upstream provider key usage.
- Unknown model alias, missing run context, disabled prototype, and unknown actor fail closed with structured errors.

## Review Notes

This milestone deliberately stops before tool execution and feedback. Its job is to establish the governed prototype runtime spine: manifest, version, route, run, message, model-call reference, and audit story in live local Supabase.
