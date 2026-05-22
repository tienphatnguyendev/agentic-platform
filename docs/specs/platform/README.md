# Agentic Platform Specs

This directory contains the engineering-owned split of the original monolithic spec at `../platform_specs.md`.

The split is optimized for implementation ownership: each spec maps to a module, contract, workflow, control plane, or release capability that can be built and verified independently.

## Reading Order

1. Start with `00-platform-charter.md` to understand purpose, users, scope, and non-goals.
2. Read `01-system-architecture.md` for the component map and runtime boundaries.
3. Read the core contracts: `02-intake-contract.md`, `03-ai-app-contract.md`, `06-model-tool-access-gateway.md`, `07-governance-registry.md`, `08-risk-security-access.md`, and `09-storage-evidence.md`.
4. Read the MVP app specs: `04-document-review-assistant.md`, `05-template-blueprints.md`, and `10-human-review-workflow.md`.
5. Read quality, release, and visibility specs: `11-evaluation-feedback-loop.md`, `12-release-cicd-rollback.md`, and `13-dashboard-business-value.md`.
6. Use `14-deliverables-roadmap-acceptance.md` to check delivery scope, phases, acceptance criteria, and future direction.

## Spec Index

| Spec | Purpose |
|---|---|
| `00-platform-charter.md` | Purpose, problem, goals, non-goals, and user groups |
| `01-system-architecture.md` | High-level architecture, platform layers, and component boundaries |
| `02-intake-contract.md` | Governed prototype intake and Prototype Spec fields |
| `03-ai-app-contract.md` | Standard contract every hardened app must implement |
| `04-document-review-assistant.md` | Fully runnable MVP Document Review Assistant requirements |
| `05-template-blueprints.md` | Starter-only RAG and Structured Workflow template blueprints |
| `06-model-tool-access-gateway.md` | Claude-only model access, MCP tool policy, and access gateway responsibilities |
| `07-governance-registry.md` | Governed assets, namespaces, permissions, audit events, and lineage |
| `08-risk-security-access.md` | AI Risk Card, risk rubric, SSO/RBAC, secrets, and sensitive data controls |
| `09-storage-evidence.md` | Supabase/MLflow boundaries, normalized core tables, and storage semantics |
| `10-human-review-workflow.md` | Streamlit review UI actions and reviewer workflow |
| `11-evaluation-feedback-loop.md` | Evaluation packs, gates, datasets, and feedback loop |
| `12-release-cicd-rollback.md` | Environments, CI/CD, promotion gates, and rollback |
| `13-dashboard-business-value.md` | Business value metrics and technical/governance dashboard views |
| `14-deliverables-roadmap-acceptance.md` | MVP deliverables, phased implementation plan, acceptance criteria, and future vision |

## Canonical Requirement Rule

Each requirement should have one canonical home. Other specs may summarize it briefly, but should link to the canonical spec instead of restating the full rule.

Examples:

- Risk-level definitions live in `08-risk-security-access.md`.
- Audit event schema and required audit event types live in `07-governance-registry.md`.
- Domain-Action Reference Table (audit event mapping) lives in `07-governance-registry.md`.
- Governed Asset Lifecycle lives in `07-governance-registry.md`.
- Sensitive Data Declaration lives in `08-risk-security-access.md`.
- Supabase and MLflow boundaries live in `09-storage-evidence.md`.
- The normalized Supabase core plus JSON snapshot storage pattern lives in `09-storage-evidence.md`.
- Supabase Storage bucket semantics and object path shape live in `09-storage-evidence.md`.
- Release gates and rollback requirements live in `12-release-cicd-rollback.md`.
- Production readiness checklist lives in `12-release-cicd-rollback.md`.
- Document Review output schema and 50 MB upload limit live in `04-document-review-assistant.md`.

## Requirement Phase Labels

Major requirements use these phase labels so the MVP can stay buildable without weakening production-readiness claims.

| Phase label | Meaning | Evidence expectation |
|---|---|---|
| Phase 1 demo | Required for the runnable Document Review demo and local Docker demonstration. | Local run evidence, sample profile workflow, basic audit/trace records, and visible review flow. |
| Phase 2 governed MVP | Required for governed `staging_uat` and repeatable hardening of Claude-first prototypes. | Intake record, AI Risk Card, AI App Contract, registry entry, policy version, evaluation run, and UAT review evidence. |
| Production gate | Required before the MVP app can claim internal production readiness. | Approved production AI App Contract, approved production AI Risk Card, release record, SSO/RBAC, evaluation gates, audit coverage, rollback evidence, and owner approvals. |

Canonical phase-gate evidence lives in `12-release-cicd-rollback.md`. Specs that own domain-specific rules should label their major requirements with one of these phases and link to the canonical home for enforcement detail.

## Source And References

This spec set is based on:

- Chapter 3, *AI Agent Platform Building Blocks*, especially minimum viable platform capabilities, reusable project templates, model access, runtime, rapid UI, persistence, authentication, evaluation, observability, and incremental platform evolution.
- Databricks Unity Catalog governance concepts: governed/securable objects, permissions, ownership, namespace organization, lineage, and auditability.
- Databricks Unity AI Gateway and MCP governance concepts: governed model/tool access, centralized visibility, permission enforcement, and credential isolation.
- MLflow GenAI concepts: tracing, evaluation, human feedback, and production-quality evidence for GenAI apps and agents.
