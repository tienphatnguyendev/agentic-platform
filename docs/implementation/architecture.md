# Agentic Platform Implementation Architecture

The MVP is contract-first. Shared contracts define environments, namespaces, state machines, risk levels, permissions, audit mappings, and access tuples before feature lanes extend the platform.

Runtime spine:

```text
sample intake fixture
  -> Risk Card / AI App Contract fixtures
  -> policy config
  -> workflow run
  -> document metadata and chunks
  -> gateway model call
  -> MLflow trace reference
  -> structured output and evidence links
  -> human review
  -> evaluation marker
  -> dashboard metrics
  -> release evidence
```

Supabase-shaped records are represented by repository interfaces and an in-memory test double for Phase 1. MLflow is represented by trace URIs until the concrete service is wired.

Runtime selection now flows through env-driven configuration:

- `PLATFORM_STORE_BACKEND=memory|supabase` selects `InMemoryPlatformStore` or `SupabasePlatformStore`
- `GATEWAY_MODEL_MODE=mock|real` selects `MockModelProvider` or `RealModeModelProvider`
- `MLFLOW_TRACKING_URI` enables `MlflowTraceRecorder`; otherwise `NoOpTraceRecorder` is used

The gateway contract shape is stable across modes; only provider wiring changes.
