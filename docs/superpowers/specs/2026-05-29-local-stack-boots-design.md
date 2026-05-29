# Local Stack Boots Design

**Date:** 2026-05-29
**Status:** Approved design for Milestone 1 implementation planning
**Parent design:** `docs/design/2026-05-29-local-prototype-platform-design.md`

## Goal

Milestone 1 establishes the local development foundation for the local-first agentic prototype platform. A developer should be able to install the project, run a real `platform` CLI command, diagnose prerequisites, start the local stack, inspect health, and stop services without deleting local data.

This milestone does not complete the builder prototype loop. It creates the stack, command surface, local safety defaults, and deterministic seed scaffolding that later milestones use for registration, chat, evaluation, dashboards, and handoff.

## Selected Approach

Use a thin Python CLI orchestrator with a real console entrypoint named `platform` in `pyproject.toml`.

The CLI owns local developer UX, environment loading, port preflight checks, health-state classification, and readable remediation messages. Docker Compose and Supabase CLI remain the actual service managers.

Alternatives rejected:

- Makefile-first command surface: faster to sketch, but it does not satisfy the required real `platform` entrypoint.
- Full Python Docker orchestration: more programmable, but too much custom machinery for the first milestone.

## Command Surface

Milestone 1 ships:

```bash
platform dev doctor
platform dev up
platform dev down
platform dev status
```

`platform dev doctor` checks prerequisites and readiness without starting services.

`platform dev up` runs fail-fast preflight checks, starts Supabase with Supabase CLI, then starts the Docker Compose stack.

`platform dev down` stops Docker Compose services and stops Supabase local services without deleting local data.

`platform dev status` reports the health of every local service as `starting`, `healthy`, `degraded`, or `unavailable`.

The CLI package lives under `apps/cli/`, with the console script wired from `pyproject.toml`:

```toml
[project.scripts]
platform = "apps.cli.main:main"
```

The command implementation must remain small and testable. Process execution, port checks, env parsing, and health probing should be separated so unit tests can run without Docker.

## Required CLI Integrations

The CLI must use the real Docker CLI and Supabase CLI for orchestration and running-state checks.

Docker requirements:

- Use `docker info` or an equivalent Docker CLI command to verify the Docker-compatible runtime is available.
- Use `docker compose` for starting, stopping, and inspecting non-Supabase services.
- Use Docker CLI inspection output such as `docker compose ps` for service running state rather than relying only on HTTP probes.
- Treat Docker CLI command failures as actionable local setup errors with remediation text.

Supabase requirements:

- Use `supabase --version` or equivalent CLI invocation to verify the Supabase CLI is installed.
- Use `supabase start` to start the local Supabase stack.
- Use `supabase stop` to stop the local Supabase stack while preserving data.
- Use `supabase status` to check whether local Supabase services are up and to discover local URLs/keys where needed.
- Treat Supabase CLI command failures as actionable local setup errors with remediation text.

HTTP health probes are still allowed and expected, but they augment CLI state. They must not be the only source of truth for whether Docker Compose or Supabase has started.

## Services

Supabase runs through the Supabase CLI and Docker stack, using Supabase local development defaults.

The non-Supabase services run through Docker Compose:

| Service | Purpose | Default local bind |
|---|---|---|
| `litellm-postgres` | LiteLLM metadata, keys, spend, routing state | internal only |
| `litellm` | LiteLLM proxy and admin surface | `127.0.0.1:4000` |
| `mlflow` | Local trace and evaluation evidence UI/server | `127.0.0.1:5000` |
| `prometheus` | Local metrics scraping | `127.0.0.1:9090` |
| `grafana` | Local monitoring dashboards | `127.0.0.1:3000` |
| `api` | Platform API health/readiness/read endpoints | `127.0.0.1:8000` |
| `streamlit` | Testbench shell that calls Platform API health/read endpoints | `127.0.0.1:8501` |

Compose files and service-specific config should follow the active repository mapping:

```text
services/litellm/
services/mlflow/
services/monitoring/
apps/api/
apps/testbench/
```

Every browser-visible service port must bind to localhost by default. No Milestone 1 config should intentionally expose Supabase, LiteLLM, MLflow, Grafana, Prometheus, Platform API, or Streamlit to a public interface.

## Health Model

Health states are:

- `healthy`: the service is running and its required health/readiness checks pass.
- `starting`: the service exists according to Docker CLI or Supabase CLI, but readiness checks are not passing yet.
- `degraded`: the service responds but an important dependency or expected capability is unavailable.
- `unavailable`: the service is not running, required CLI state is absent, port is closed, or the health probe fails hard.

Required status sources:

- Docker runtime status from Docker CLI.
- Docker Compose service state from Docker CLI.
- Supabase service state and local URLs from Supabase CLI.
- HTTP probes for LiteLLM, MLflow, Prometheus, Grafana, Platform API, and Streamlit where useful.
- Dependency checks for known relationships, especially LiteLLM to its Postgres store and Streamlit to Platform API.

`platform dev status` should summarize services in a human-readable table and return a non-zero exit code when required services are unavailable. Degraded services should be visible but not confused with healthy services.

## Preflight And Port Behavior

`platform dev up` must fail before starting services when a required host port is occupied by an unrelated process.

Default required host ports:

- LiteLLM: `4000`
- MLflow: `5000`
- Prometheus: `9090`
- Grafana: `3000`
- Platform API: `8000`
- Streamlit: `8501`
- Supabase local defaults as reported or expected by Supabase CLI, including API and Studio ports

Port checks should produce actionable output that names the blocked port, the service that needs it, and a recovery hint. The first implementation may use fixed defaults rather than broad port override support.

## Environment And Secrets

`.env.example` must document local-only configuration grouped by platform, LiteLLM, provider keys, Supabase, MLflow, Prometheus, Grafana, API, and Streamlit.

Secret handling rules:

- `.env` remains gitignored.
- Doctor and status commands never print raw secret values.
- Secret checks report only `set`, `missing`, `placeholder`, or `non-local-looking`.
- Provider keys are optional when no-model or dry-run mode is explicitly configured.
- Local setup guidance must warn that provider keys, LiteLLM master keys, Supabase service keys, and connector credentials must stay local and must not be committed.
- Browser-visible API and Streamlit responses must never return upstream provider keys, LiteLLM virtual key values, Supabase service keys, or connector credentials.

`platform dev doctor` should warn when local mode is configured with remote-looking service URLs, such as a hosted Supabase URL, unless the user has explicitly opted into that later mode. Milestone 1 is local-first.

## Seed Scaffolding

Milestone 1 creates deterministic seed files even if later milestones add richer behavior.

Required seeded model aliases:

- `support.fast`
- `support.cheap`
- `analysis.strong`

Required local identities:

- `local_builder`
- `local_reviewer`
- `local_readonly`

Required connector names:

- `prototype-store`
- `support-kb`
- `jira`
- `slack`

Required starter prototype/evaluation seed:

- starter prototype name: `support_agent`
- at least five starter eval cases
- eval coverage for happy-path chat, retrieval, missing-auth denial, proposed-write behavior, and structured-error behavior

Supabase migration and seed files must create the starter platform records needed by later milestones: prototype metadata, identities, local permissions, connector definitions, model route references, and evaluation cases. LiteLLM config must seed or declare the required model aliases without storing upstream provider secrets in source.

## Minimal API And Testbench

Milestone 1 may implement thin placeholders for API and Streamlit, but they must prove service wiring.

Platform API minimum:

- `/health`
- `/ready`
- a public local config/read endpoint that returns only non-secret values

Streamlit testbench minimum:

- launches successfully under Docker Compose
- shows a local testbench shell
- calls the Platform API health or readiness endpoint
- never displays raw secret values

These placeholders should stay thin so later milestones can add registration, chat, actions, feedback, and dashboard views without rewiring the stack.

## Testing Strategy

Fast tests should not require Docker or Supabase to be running.

Required fast tests:

- env parsing and secret-status classification
- port preflight behavior
- command construction for Docker CLI and Supabase CLI
- Docker/Supabase command failure classification
- health-state classification
- CLI output behavior for doctor and status with mocked process/HTTP probes
- config tests that verify Compose binds host ports to `127.0.0.1`
- config tests that verify required services, LiteLLM aliases, Prometheus scrape targets, identities, connector names, and eval cases exist

Required local smoke verification:

```bash
platform dev doctor
platform dev up
platform dev status
platform dev down
```

The smoke flow should use real Docker CLI and Supabase CLI checks. It can be documented as a local integration verification rather than part of every fast pytest run.

## Acceptance Criteria

Milestone 1 is complete when:

- `platform` is installed as a real Python console script from `pyproject.toml`.
- `platform dev doctor` checks Docker CLI, Supabase CLI, required ports, `.env` status, model-mode readiness, and local-only safety.
- `platform dev up` fails fast on occupied ports before starting services.
- `platform dev up` starts Supabase through Supabase CLI and starts non-Supabase services through Docker Compose.
- `platform dev status` uses Docker CLI and Supabase CLI state plus health probes to classify all services as `starting`, `healthy`, `degraded`, or `unavailable`.
- `platform dev down` stops non-Supabase services and Supabase while preserving local data.
- LiteLLM has a local Postgres metadata store and seeded model aliases including `support.fast`.
- Supabase migration/seed scaffolding defines starter prototype, identities, permissions, connectors, and eval cases.
- MLflow, Prometheus, Grafana, Platform API, and Streamlit are reachable on localhost when started.
- Prometheus scrapes local LiteLLM and platform metrics targets without exposing them beyond localhost.
- API and Streamlit health/read endpoints do not expose provider keys, LiteLLM virtual keys, Supabase service keys, or connector credentials.
- `.env.example` documents required local variables and local-only secret guidance.

## Implementation Notes

The implementation plan should preserve the current repo reset shape and avoid reviving archived code paths accidentally. Archived implementation under `docs/archive/2026-05-29-legacy-code/` may be used only as reference.

Because the current worktree contains many unrelated local changes from the rebuild, implementation should touch only the files required for this milestone and should not revert deleted legacy files.
