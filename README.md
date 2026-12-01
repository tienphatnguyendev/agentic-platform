# Agentic Platform

Local-first platform for building governed AI prototypes quickly, with a path from a business-builder laptop to team hardening.

This repository is currently a **platform monorepo**. Platform engineers use it to run the local platform blocks, maintain the SDK, and support builders. Business builders use the same checkout today to create and test prototypes, but should mostly work inside `prototypes/` and `platform_sdk`.

The active product goal is simple: a business builder should be able to create or modify a governed AI agent on a local laptop, register it, run it through platform-owned routes, and leave behind useful evidence in Supabase, LiteLLM, MLflow, and monitoring.

## Repository

Pull this repository:

```bash
git clone https://github.com/tienphatnguyendev/agentic-platform.git
cd agentic-platform
```

Use `uv` for Python dependency management. Do not use ad hoc `pip install` flows for local development unless you are debugging packaging itself.

```bash
uv sync
```

## Who This Repo Is For

| Audience | Uses this repo to | Should mostly touch |
|---|---|---|
| Platform engineers | Operate the local stack, own platform APIs, maintain the SDK, wire governance and evidence stores. | `apps/`, `platform_sdk/`, `services/`, `compose.yaml`, `tests/` |
| Business builders | Write agent logic and metadata, register a prototype, run it locally, inspect the result. | `prototypes/<agent_name>/prototype.py`, `prototypes/<agent_name>/prototype.yaml` |
| Reviewers and architects | Understand trust boundaries, model routing, audit evidence, and promotion readiness. | `README.md`, `docs/design/`, `docs/runbooks/`, Supabase records |

Business builders are the customer of the platform experience. Platform engineers are the first operators of this repository.

## Current Status

This is a local prototype platform, not a production SaaS runtime.

Implemented now:

- Local CLI entrypoint: `platform dev doctor`, `up`, `down`, `status`.
- Local stack through Docker Compose and Supabase CLI.
- FastAPI Platform API with health, public config, prototype registration, run creation, message execution, and metrics endpoints.
- Supabase-backed prototype registry, versioning, model routes, runs, messages, model calls, sessions, and audit events.
- Builder SDK primitives: `PlatformDeps`, `platform_context`, `platform_model`, `PlatformError`, redaction helpers.
- Support agent with policy lookup, local Jira drafts, and reviewer approval.
- Streamlit chat testbench and evaluation dashboard.
- Evaluation replay through the regular chat runtime, with platform checks and MLflow batch metrics.
- Tests for SDK, API, CLI, config, and Supabase-live flows.

Planned work includes the handoff bundle command and deployment overlays for test and production environments.

## Support agent walkthrough

The demo uses sample policies, local identities, and five fictional support scenarios. The Jira and Slack connectors simulate their actions locally.

- [Support agent and evaluation cases](prototypes/support_agent/) show policy lookup, billing escalation, and access checks.
- [Evaluation service](apps/api/services/evaluations.py) replays cases through the same run service as chat.
- [Approval and feedback tests](tests/api/test_actions_feedback_api.py) show how the platform records decisions on proposed Jira actions.

With the [local platform](#start-the-local-platform) running and a model route configured, replay the sample cases with:

```bash
uv run platform eval support_agent --judge-mode disabled
```

## Architecture

The platform keeps builder code small and moves platform concerns into shared blocks:

```mermaid
flowchart TD
    Builder["Business builder prototype<br/>prototypes/<agent>/prototype.py"]
    SDK["platform_sdk<br/>PlatformDeps, platform_model, errors"]
    API["Platform API<br/>FastAPI control plane"]
    SB["Supabase local<br/>registry, runs, messages, audits"]
    LLM["LiteLLM proxy<br/>model aliases, virtual keys, spend, metrics"]
    ML["MLflow<br/>trace and evaluation evidence"]
    Mon["Prometheus and Grafana<br/>metrics and dashboards"]
    UI["Streamlit testbench<br/>local builder UI"]
    Provider["Upstream model provider<br/>OpenAI or compatible"]

    Builder --> SDK
    UI --> API
    API --> SB
    API --> Builder
    SDK --> LLM
    LLM --> Provider
    API --> ML
    LLM --> Mon
    API --> Mon
```

### Platform Blocks

| Block | Location | Responsibility | Default local port |
|---|---|---|---|
| CLI | `apps/cli/` | Local orchestration, preflight checks, prototype registration. | n/a |
| Platform API | `apps/api/` | Registry, run creation, message execution, structured errors, metrics. | `8000` |
| Builder SDK | `platform_sdk/` | Runtime context, model alias enforcement, LiteLLM client construction, redaction. | n/a |
| Testbench | `apps/testbench/` | Builder-facing local UI. Currently exposes API health. | `8501` |
| LiteLLM | `services/litellm/` | Model gateway, aliases, virtual-key boundary, provider credentials. | `4000` |
| Supabase | `services/supabase/` | Local workflow truth: prototypes, identities, permissions, runs, messages, audits. | `54321` API |
| MLflow | Compose service | AI evidence store for traces and evaluation references. | `5000` |
| Prometheus | `services/monitoring/` | Scrapes LiteLLM and Platform API metrics. | `9090` |
| Grafana | Compose service | Local dashboard shell. | `3000` |

## Key Design Choices and Tradeoffs

| Choice | Why | Tradeoff |
|---|---|---|
| Local-first monorepo | A fresh checkout can run the platform, SDK, starter prototype, tests, and service configs together. | Business builders see more infrastructure than they eventually should. A separate template repo should come later. |
| `uv` for Python | Fast, reproducible local setup and lockfile-backed Docker builds. | Contributors need `uv` installed instead of relying on system Python alone. |
| LiteLLM as model gateway | Reuses provider routing, virtual keys, budgets, spend, and Prometheus metrics. | Prototype runtime depends on a gateway and virtual-key setup rather than direct provider SDK calls. |
| Supabase as workflow truth | Local Postgres/Auth/Storage stack is realistic and queryable. | Local startup has more moving parts than an in-memory demo. |
| Platform API owns runs | Builder code exposes `run_chat`; the platform owns sessions, run IDs, trace IDs, permissions, and audits. | Builders cannot bypass platform policy by turning a prototype into its own web service. |
| SDK-first builder contract | Builders import a small SDK and avoid infrastructure wiring. | SDK surface must stay narrow and carefully versioned. |
| Local-only governance now | Audit, permissions, and redaction are present from day one. | These records are evidence for hardening, not production approval. |

## Trust Boundaries

- Browser and Streamlit input are untrusted.
- Prototype code defines business behavior, but does not authorize itself.
- `platform_sdk` receives run context from the Platform API and enforces the allowed model alias.
- LiteLLM owns provider credentials, virtual keys, and upstream model calls.
- Supabase is the source of truth for local registry, identities, permissions, runs, messages, model calls, and audits.
- MLflow is evidence storage, not the authority for run state or policy.

Never commit `.env`, provider API keys, LiteLLM keys, Supabase service keys, connector credentials, or generated local data.

## Local Prerequisites

Install:

- Git
- Docker Desktop or another Docker-compatible runtime
- Supabase CLI
- `uv`

Required local ports:

| Service | Port |
|---|---:|
| Grafana | `3000` |
| LiteLLM | `4000` |
| MLflow | `5000` |
| Platform API | `8000` |
| Streamlit testbench | `8501` |
| Prometheus | `9090` |
| Supabase API | `54321` |
| Supabase DB | `54322` |
| Supabase Studio | `54323` |
| Supabase Inbucket | `54324` |

## Start the Local Platform

1. Install dependencies:

```bash
uv sync
```

2. Create local environment config:

```bash
cp .env.example .env
```

3. Keep dry-run mode for first boot, or add provider keys for real model calls:

```bash
# Optional for real LiteLLM-backed model calls
OPENAI_API_KEY=...

# Required when executing a prototype message through platform_model()
PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT=...
```

`platform prototype register` can validate the starter prototype without a provider key because registration uses dry-run import behavior. Runtime message execution through `platform_model()` needs a LiteLLM virtual key and a configured upstream provider.

4. Run preflight checks:

```bash
platform dev doctor
```

5. Start Supabase and the Docker Compose platform blocks:

```bash
platform dev up
```

6. Inspect service health:

```bash
platform dev status
```

7. Open local surfaces:

| Surface | URL |
|---|---|
| Platform API health | `http://localhost:8000/health` |
| Public platform config | `http://localhost:8000/config/public` |
| Streamlit testbench | `http://localhost:8501` |
| LiteLLM proxy | `http://localhost:4000` |
| MLflow | `http://localhost:5000` |
| Prometheus | `http://localhost:9090` |
| Grafana | `http://localhost:3000` |
| Supabase Studio | See `supabase --workdir services/supabase status` |

8. Stop the stack without deleting local data:

```bash
platform dev down
```

## Business Builder: Create Your First Agent

Today builders work in this repository. The future target is a smaller starter repository, but the current source of truth is:

```bash
git clone https://github.com/tienphatnguyendev/agentic-platform.git
cd agentic-platform
uv sync
cp .env.example .env
platform dev doctor
platform dev up
```

### Step 1: Start from the Starter Prototype

The starter agent is:

```text
prototypes/support_agent/
  prototype.py
  prototype.yaml
```

`prototype.py` exposes one platform entrypoint:

```python
from pydantic_ai import Agent

from platform_sdk import PlatformDeps, platform_model


async def run_chat(message: str, deps: PlatformDeps) -> str:
    agent = Agent(
        platform_model("support.fast"),
        deps_type=PlatformDeps,
        instructions="You are a concise support agent.",
    )
    result = await agent.run(message, deps=deps)
    return str(result.output)
```

`prototype.yaml` declares the platform metadata:

```yaml
name: support_agent
namespace: support.local.support_agent
owner: local_builder
environment: dev
model_alias: support.fast
risk_level: low
auth_required: true
```

### Step 2: Create a New Prototype

Copy the starter:

```bash
cp -R prototypes/support_agent prototypes/my_first_agent
```

Edit:

```text
prototypes/my_first_agent/prototype.py
prototypes/my_first_agent/prototype.yaml
```

Keep these rules:

- `prototype.yaml` `name` must match the folder name.
- `namespace` should be lowercase dot-separated text such as `support.local.my_first_agent`.
- `model_alias` must be one of the platform-seeded aliases, such as `support.fast`.
- Prototype code should expose `async def run_chat(message: str, deps: PlatformDeps) -> str`.
- Do not read provider keys or Supabase service keys in prototype code.

### Step 3: Register the Prototype

Register with the platform:

```bash
platform prototype register my_first_agent
```

List registered prototypes:

```bash
platform prototype list
```

Registration validates:

- Manifest shape and governance metadata.
- Source fingerprint.
- Import-time safety through dry-run model behavior.
- Supabase registry and audit persistence.

### Step 4: Create a Run Through the Platform API

Create a run as the seeded local builder:

```bash
curl -s http://localhost:8000/runs \
  -H "content-type: application/json" \
  -d '{"prototype_name":"my_first_agent","actor_id":"local_builder"}'
```

Save the returned `prototype_run_id`, then execute a message:

```bash
curl -s http://localhost:8000/runs/<prototype_run_id>/messages \
  -H "content-type: application/json" \
  -d '{"message":"Help me understand the refund policy for a delayed order."}'
```

Read the run record:

```bash
curl -s http://localhost:8000/runs/<prototype_run_id>
```

The Platform API records the run, chat messages, model-call attempt, route metadata, status, and audit event IDs in Supabase.

## Platform Engineer: Deploy the Local Platform Blocks

Use the CLI as the deployment control point for local development:

```bash
platform dev doctor
platform dev up
platform dev status
platform dev down
```

`platform dev up` performs:

1. `.env` existence check.
2. Docker CLI readiness check.
3. Supabase CLI readiness check.
4. Required-port check.
5. Local-only environment warning check.
6. `supabase --workdir services/supabase start`.
7. `docker compose --project-name agentic-platform-local -f compose.yaml up -d`.

The Compose stack deploys:

- `litellm-postgres`
- `litellm`
- `mlflow`
- `prometheus`
- `grafana`
- `api`
- `streamlit`

Supabase is started by the Supabase CLI from `services/supabase`.

## API Surface

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | API liveness. |
| `GET` | `/ready` | Dependency configuration readiness. |
| `GET` | `/config/public` | Non-secret local URLs and seeded platform names. |
| `GET` | `/prototypes` | List registered prototypes. |
| `POST` | `/prototypes/{name}/register` | Register a prototype from `prototypes/<name>`. |
| `POST` | `/runs` | Create a prototype run for a seeded actor. |
| `POST` | `/runs/{run_id}/messages` | Execute one message against the prototype entrypoint. |
| `GET` | `/runs/{run_id}` | Read run status, messages, model calls, and audit IDs. |
| `GET` | `/metrics` | Prometheus metrics. |

## Repo Decomposition Strategy

Do not split this into several repositories yet. The local loop is still being proven, and one monorepo keeps platform, SDK, services, and tests versioned together.

Internal decomposition is the right next step:

```text
platform_sdk/              Builder-facing SDK
prototypes/                Builder-authored agents
apps/api/                  Platform control plane
apps/cli/                  Local operator CLI
apps/testbench/            Builder test UI
services/supabase/         Workflow truth
services/litellm/          Model gateway config
services/mlflow/           Local evidence service files
services/monitoring/       Metrics and dashboards
docs/                      Architecture, runbooks, promotion notes
```

Future repo split, after the local builder loop is stable:

| Future repo | Purpose |
|---|---|
| `agentic-platform` | Platform runtime, SDK, CLI, services, governance contracts. |
| `agentic-agent-template` | Minimal builder starter with one agent and a small README. |
| `agentic-prototypes` | Shared example agents and reusable business prototypes. |
| `agentic-deployments` | Team, staging, UAT, or production deployment overlays. |

## Development and Verification

Run the main non-live suite:

```bash
PYTHONPATH=platform:backend uv run pytest tests -m "not supabase_live" -v
```

Run the SDK/API/CLI/config subset:

```bash
uv run pytest tests/sdk tests/api tests/cli tests/config -v
```

Run Supabase-live tests only when the local Supabase stack is running and `.env` has local Supabase credentials:

```bash
SUPABASE_URL=http://127.0.0.1:54321 \
SUPABASE_SERVICE_ROLE_KEY=<local-service-role-key> \
uv run pytest tests/integration/test_sdk_prototype_runs_supabase.py -m supabase_live -v
```

Build the platform image:

```bash
docker build -f Dockerfile .
```

## Documentation

Active design:

- `docs/design/2026-05-29-local-prototype-platform-design.md`

Runbooks:

- `docs/runbooks/local-stack-boots.md`

The [original implementation notes](docs/implementation/) and [platform specifications](docs/specs/platform/) describe earlier design decisions.

## Production Standard, Local Scope

This repository uses production-style boundaries even in local mode:

- Model calls route through LiteLLM aliases and virtual keys.
- Platform API owns runs, sessions, and audit IDs.
- Supabase stores workflow truth.
- Errors are structured through `PlatformError`.
- Secrets are redacted before persistence.
- Prometheus metrics are exposed.
- Tests cover SDK contracts, registration, API behavior, CLI behavior, and local stack configuration.

That does not mean the current stack is production-ready. Treat local records as evidence for team hardening, not as UAT or production approval.

## Third-party notices

The Claude Code skills in `.claude/skills/` come from [Superpowers](https://github.com/obra/superpowers/tree/f2cbfbefebbfef77321e4c9abc9e949826bea9d7). The session-start hook was adapted from that project. See the [upstream MIT license](.claude/LICENSE).
