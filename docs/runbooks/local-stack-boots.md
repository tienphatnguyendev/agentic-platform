# Local Stack Boots Runbook

This runbook verifies Milestone 1 with real Docker CLI and Supabase CLI commands.

## Prerequisites

- Docker Desktop or another Docker-compatible runtime is running.
- Supabase CLI is installed and on `PATH`.
- `.env` exists from `.env.example`.
- Required local ports are free: `3000`, `4000`, `5000`, `8000`, `8501`, `9090`, `54321`, `54322`, `54323`, and `54324`.

## Smoke Flow

```bash
platform dev doctor
platform dev up
platform dev status
platform dev down
```

Expected result:

- `doctor` reports no blocking issues.
- `up` starts Supabase with Supabase CLI and the non-Supabase stack with Docker Compose.
- `status` shows each service as `healthy` or `starting` during boot, then `healthy` once ready.
- `down` stops Docker Compose services and Supabase without deleting local volumes.

## Manual URLs

- LiteLLM: http://localhost:4000
- MLflow: http://localhost:5000
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000
- Platform API: http://localhost:8000/health
- Streamlit testbench: http://localhost:8501
- Supabase API and Studio: run `supabase --workdir services/supabase status`
