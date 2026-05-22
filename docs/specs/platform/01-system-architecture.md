# System Architecture

## High-Level Architecture

```text
Many Claude-first business prototypes
        v
Governed Intake Layer
        v
Minimum Viable Agentic Platform Core
        v
Agentic Governance Control Plane
        v
Delivery & Runtime Layer
        v
Business Value + Evaluation Feedback Loop
```

## Architecture Layers

### Governed Intake Layer

The intake layer converts a Claude prototype into a governable candidate for hardening.

Canonical intake requirements live in `02-intake-contract.md`.

### Minimum Viable Agentic Platform Core

The platform core provides the minimum reusable technical building blocks needed to harden Claude prototypes.

Core components:

- FastAPI backend
- Streamlit internal UI
- approved Claude-only model access
- optional governed MCP tool layer
- Supabase operational store
- MLflow tracing and evaluation layer
- reusable AI app templates
- human review workflow
- source/evidence display pattern
- audit event emission

### First Workflow Types

The MVP supports **text and document workflows only**.

The only fully working MVP app is the **Document Review Assistant**. The Internal Knowledge/RAG Assistant and Structured Workflow Assistant are included as starter blueprints, not fully runnable production apps in the MVP.

Canonical template requirements live in:

- `04-document-review-assistant.md`
- `05-template-blueprints.md`

### Agentic Governance Control Plane

The governance control plane is inspired by Databricks Unity Catalog patterns, but it is not a full Databricks implementation.

Govern important agentic assets as controlled objects with ownership, permissions, environment binding, lineage, audit events, and release approval.

Canonical governance requirements live in `07-governance-registry.md`.

### Delivery & Runtime Layer

The delivery layer turns a hardened app into a controlled internal release.

Canonical runtime, CI/CD, release, and rollback requirements live in `12-release-cicd-rollback.md`.

### Business Value + Evaluation Feedback Loop

The platform must measure both technical health and business value.

Canonical business value metrics live in `13-dashboard-business-value.md`.

Canonical AI quality and evaluation requirements live in `11-evaluation-feedback-loop.md`.

## Implementation Boundary

This architecture should stay lightweight for MVP. It should provide a repeatable hardening path, not a full enterprise platform portal, AI asset marketplace, complex policy engine, or Kubernetes-first operating model.
