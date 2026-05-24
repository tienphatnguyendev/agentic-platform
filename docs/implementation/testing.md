# Testing Strategy

Use `PYTHONPATH=platform:backend python3 -m unittest discover -s tests -p 'test_*.py' -v`.

Pytest path:

- `UV_CACHE_DIR=.uv-cache uv run pytest -q`

Local boot checks:

- API runtime contract: `PYTHONPATH=platform:backend python3 -m app.main` then `GET /health`
- Streamlit shell: `python3 frontend/streamlit_app/app.py`
- Docker startup: `docker compose -f infra/docker-compose.yml up --build`

Coverage targets:

- unit tests for shared contracts, state machines, namespace validation, audit mapping, release gates
- integration tests for storage-shaped records, gateway denial, audit events
- e2e tests for the Document Review happy path and pre-model validation failures

The first implementation avoids network dependency installation so tests can run in the local sandbox.

Managed service adapter checks:

- runtime config validation for env contract
- Supabase adapter persistence for workflow runs, evidence links, and audit events
- MLflow no-op/real recorder wiring through gateway bootstrap
