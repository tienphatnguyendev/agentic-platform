# Local-First Real-Services Setup

## Direction

- Local development uses Docker Compose as the primary workflow.
- Runtime configuration is env-driven through:
  - `AGENTIC_ENVIRONMENT`
  - `PLATFORM_STORE_BACKEND` (`memory` or `supabase`)
  - `SUPABASE_URL`
  - `SUPABASE_SERVICE_ROLE_KEY`
  - `MLFLOW_TRACKING_URI`
  - `GATEWAY_MODEL_MODE` (`mock` or `real`)
  - `POLICY_VERSION`
- Managed dev services are supported now through:
  - `SupabasePlatformStore` for operational persistence
  - `MlflowTraceRecorder` for trace/evaluation evidence
- Model calls remain mock-first in `dev` by default (`GATEWAY_MODEL_MODE=mock`).

## Local Workflow

1. Copy `.env.example` to `.env`.
2. For local in-memory mode keep:
   - `PLATFORM_STORE_BACKEND=memory`
   - `GATEWAY_MODEL_MODE=mock`
3. For managed dev services set:
   - `PLATFORM_STORE_BACKEND=supabase`
   - `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`
   - `MLFLOW_TRACKING_URI`
4. Start local runtime:
   - `docker compose -f infra/docker-compose.yml up --build`

Health check:

- API: `GET /health` returns runtime config snapshot (`environment`, `store_backend`, `gateway_model_mode`, `policy_version`).
- Streamlit shell surfaces the same runtime contract values.

## Online Blueprint (Cloud-Agnostic)

`staging_uat` and `internal_production` use the same control pattern with different approvals:

- managed container runtime for API/Streamlit services
- managed Supabase project as operational source of truth
- managed MLflow tracking backend for AI evidence
- enterprise SSO/RBAC identity provider for reviewer and operator auth
- secret manager for provider and service credentials
- GitHub Actions promotion path with release manifests and rollback evidence

Cloud provider choice is intentionally deferred; capability requirements are fixed regardless of provider.

## Promotion Sequence And Fail-Closed Gates

Promotion flow:

`dev build/test -> staging_uat gated promote -> internal_production manual + hard-gate approval`

Gate expectations:

- deny if Risk Card or AI App Contract approval is missing
- deny if required review policy or review evidence is missing
- deny if policy version or permission context is missing
- deny if hard evaluation gates fail
- deny if audit coverage is not `1.0`
- deny if rollback rehearsal evidence is missing
