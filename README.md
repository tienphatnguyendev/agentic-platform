# Agentic Platform

Fresh local-first rebuild for a business-builder AI prototype platform.

The previous implementation and previous Claude-first specs have been archived at:

`docs/archive/2026-05-29-legacy-code/`

`docs/archive/2026-05-29-legacy-specs/`

## Local Stack Quick Start

Install the project in editable mode:

```bash
uv sync
```

Copy local environment defaults:

```bash
cp .env.example .env
```

Check local prerequisites and occupied ports:

```bash
platform dev doctor
```

Start the local stack:

```bash
platform dev up
```

Inspect service health:

```bash
platform dev status
```

Stop the stack without deleting local data:

```bash
platform dev down
```

Milestone 1 is local-only. Do not commit `.env`, provider keys, LiteLLM keys, Supabase service keys, or connector credentials.

## Direction

The new skeleton is optimized for local prototype speed:

- `platform_sdk/` - business-builder SDK surface such as `platform_model`, `requires_auth`, managed connectors, and prototype registration.
- `prototypes/` - runnable prototype apps authored by business builders.
- `apps/` - platform-owned app shells such as chat testbench, admin, and review UIs.
- `services/litellm/` - self-hosted LiteLLM gateway configuration.
- `services/supabase/` - local Supabase schema, migrations, and seed data.
- `services/mlflow/` - local evaluation and trace evidence setup.
- `services/monitoring/` - Prometheus/Grafana style monitoring configuration.
- `dashboards/` - business, evaluation, observability, and governance dashboards.
- `tests/` - new test suite for SDK contracts and local prototype flow.
- `docs/design/` - active design specs for the new implementation.

## First Build Target

Create a 30-minute local path where a business builder can:

1. Start the local stack.
2. Create a prototype using `platform_sdk`.
3. Test it in a quick chat UI.
4. Route LLM calls through self-hosted LiteLLM.
5. Store prototype metadata and workflow state in local Supabase.
6. Capture traces/evaluations in MLflow.
7. See basic monitoring and usage metrics.

## Active Spec

The active canonical design is:

`docs/design/2026-05-29-local-prototype-platform-design.md`

The archived specs are historical context only and should not drive new implementation unless a requirement is deliberately reintroduced into the active design.

Must use uv
