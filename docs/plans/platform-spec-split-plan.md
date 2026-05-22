# Platform Spec Split Plan

Source spec: `docs/specs/platform_specs.md`

Goal: split the monolithic platform specification into smaller engineering-owned specs that map to implementation modules, stable interfaces, and testable platform capabilities.

This plan does not physically split the current spec. It defines the target structure, canonical ownership rules, source-to-target mapping, and safe migration order.

## Split Principles

1. Optimize for implementation ownership, not only reader journey.
2. Give each requirement exactly one canonical home.
3. Let other specs reference canonical requirements instead of restating them.
4. Keep MVP boundaries close to the modules that must enforce them.
5. Separate runnable MVP app requirements from starter blueprint requirements.
6. Separate product/platform intent from engineering contracts.
7. Preserve the current monolithic spec until the split is reviewed.

## Target Directory

Create the split specs under:

```text
docs/specs/platform/
```

Target files:

```text
docs/specs/platform/
  README.md
  00-platform-charter.md
  01-system-architecture.md
  02-intake-contract.md
  03-ai-app-contract.md
  04-document-review-assistant.md
  05-template-blueprints.md
  06-model-tool-access-gateway.md
  07-governance-registry.md
  08-risk-security-access.md
  09-storage-evidence.md
  10-human-review-workflow.md
  11-evaluation-feedback-loop.md
  12-release-cicd-rollback.md
  13-dashboard-business-value.md
  14-deliverables-roadmap-acceptance.md
```

Small refinement from the earlier outline: intake gets its own spec because the governed intake artifacts are implemented by a different surface than the hardened app runtime contract.

## Engineering Ownership Model

| Target spec | Primary implementation owner | Main responsibility |
|---|---|---|
| `README.md` | Platform lead | Spec index, reading order, cross-reference rules |
| `00-platform-charter.md` | Product/platform lead | Purpose, users, goals, non-goals, MVP positioning |
| `01-system-architecture.md` | Architecture/backend lead | High-level architecture, component boundaries, platform layers |
| `02-intake-contract.md` | Platform workflow/backend lead | Prototype intake schema, required intake artifacts, intake workflow |
| `03-ai-app-contract.md` | Backend/template lead | Contract every hardened app must implement |
| `04-document-review-assistant.md` | App/template lead | Fully runnable MVP document-review app requirements |
| `05-template-blueprints.md` | Template lead | Non-runnable starter blueprints and maturity labels |
| `06-model-tool-access-gateway.md` | Platform/backend/security lead | Claude route, MCP tools, access gateway, trace IDs, credential isolation |
| `07-governance-registry.md` | Governance/backend lead | Governed assets, namespace, permissions, audit, lineage |
| `08-risk-security-access.md` | Security/governance lead | Risk rubric, AI Risk Card, SSO/RBAC, secrets, sensitive data |
| `09-storage-evidence.md` | Data/platform lead | Supabase and MLflow boundaries, conceptual entities, evidence links |
| `10-human-review-workflow.md` | App/UI/backend lead | Review UI actions, review state, reviewer workflow |
| `11-evaluation-feedback-loop.md` | Evaluation/ML platform lead | Eval packs, hard/soft gates, datasets, feedback promotion |
| `12-release-cicd-rollback.md` | DevOps/platform lead | Environments, CI/CD, release gates, rollback requirements |
| `13-dashboard-business-value.md` | Analytics/platform UI lead | Business metrics, technical dashboard, value reporting |
| `14-deliverables-roadmap-acceptance.md` | Platform lead | Deliverables, phases, acceptance criteria, future vision |

## Canonical Home Rules

| Requirement area | Canonical home | Reference from |
|---|---|---|
| MVP purpose, scope, users, non-goals | `00-platform-charter.md` | All specs as needed |
| Architecture layers and component map | `01-system-architecture.md` | All implementation specs |
| Prototype Spec fields | `02-intake-contract.md` | `07`, `08`, `12`, `14` |
| Standard hardened app contract | `03-ai-app-contract.md` | `04`, `05`, `10`, `11`, `12` |
| Document Review app output schema and 50 MB limit | `04-document-review-assistant.md` | `03`, `09`, `10`, `11`, `14` |
| RAG and Structured Workflow blueprint maturity | `05-template-blueprints.md` | `00`, `01`, `14` |
| Claude-only route, MCP policy, access gateway | `06-model-tool-access-gateway.md` | `03`, `07`, `08`, `12` |
| Governed assets, permissions, audit schema/events, lineage | `07-governance-registry.md` | `02`, `06`, `08`, `09`, `10`, `12`, `13` |
| Risk rubric, AI Risk Card, SSO/RBAC, sensitive data | `08-risk-security-access.md` | `02`, `06`, `10`, `12` |
| Supabase vs MLflow boundary | `09-storage-evidence.md` | `04`, `07`, `10`, `11`, `13` |
| Human review actions and workflow | `10-human-review-workflow.md` | `03`, `04`, `08`, `11`, `12` |
| Evaluation pack, gates, datasets, feedback loop | `11-evaluation-feedback-loop.md` | `03`, `04`, `10`, `12`, `13` |
| Promotion gates, CI/CD, rollback | `12-release-cicd-rollback.md` | `03`, `06`, `07`, `08`, `11`, `14` |
| Business value and dashboard metrics | `13-dashboard-business-value.md` | `00`, `09`, `11`, `14` |
| MVP deliverables, phases, acceptance, future vision | `14-deliverables-roadmap-acceptance.md` | `README.md`, all specs |

## Source-To-Target Mapping

| Source lines | Current section | Target file | Migration action |
|---|---|---|---|
| 1-4 | Title headers | `README.md`, `00-platform-charter.md` | Normalize into a platform spec title and remove duplicate `# SPECS.md`. |
| 5-16 | Purpose | `00-platform-charter.md` | Move verbatim with light heading cleanup. |
| 17-39 | Problem Statement | `00-platform-charter.md` | Move verbatim. |
| 40-53 | Goals | `00-platform-charter.md` | Move verbatim. |
| 54-75 | Non-Goals | `00-platform-charter.md` | Move verbatim and treat as canonical MVP exclusions. |
| 76-103 | Users | `00-platform-charter.md` | Move verbatim. |
| 104-121 | High-Level Architecture | `01-system-architecture.md` | Move as the top-level architecture diagram. |
| 122-152 | Architecture Layers: Governed Intake Layer | `02-intake-contract.md` | Move intake artifact list and principles. Add a short reference from `01`. |
| 153-177 | Platform Core and first workflow types | `01-system-architecture.md` | Move core component list. Reference `04` and `05` for template maturity. |
| 178-206 | Governance Control Plane summary | `07-governance-registry.md` | Move as governance MVP boundary. Add architecture summary reference from `01`. |
| 207-237 | Delivery and runtime layer | `12-release-cicd-rollback.md` | Move release stages, Docker runtime, and GitHub Actions requirements. Add a short runtime reference from `01`. |
| 238-265 | Business Value + Evaluation Feedback Loop | `13-dashboard-business-value.md`, `11-evaluation-feedback-loop.md` | Split business signals to `13`; AI quality signals to `11`; add cross-references both ways. |
| 266-288 | Approved Claude / Model Access | `06-model-tool-access-gateway.md` | Move as canonical Claude-only model access requirements. |
| 289-298 | Reusable Templates overview | `05-template-blueprints.md` | Move maturity labels. Reference `04` for runnable Document Review requirements. |
| 299-338 | Template 1: Document Review Assistant | `04-document-review-assistant.md` | Move as canonical runnable MVP app spec. |
| 339-357 | Template 2: Internal Knowledge / RAG Assistant | `05-template-blueprints.md` | Move as starter blueprint only. |
| 358-378 | Template 3: Structured Workflow Assistant | `05-template-blueprints.md` | Move as starter blueprint only. |
| 379-400 | AI App Contract | `03-ai-app-contract.md` | Move as canonical hardened app contract. |
| 401-420 | Streamlit Review UI | `10-human-review-workflow.md` | Move review actions and UI interaction rule. Move risk-level rule reference to `08`. |
| 421-442 | Supabase Operational Store | `09-storage-evidence.md` | Move as canonical Supabase responsibility and conceptual entity list. |
| 443-466 | MLflow AI Evidence Layer | `09-storage-evidence.md` | Move as canonical MLflow responsibility and Supabase/MLflow boundary. |
| 467-512 | Optional MCP Tool Layer | `06-model-tool-access-gateway.md` | Move as canonical MCP tool policy and write-action flow. |
| 513-522 | Governance principle | `07-governance-registry.md` | Move as opening principle. |
| 523-543 | Governed Agentic Assets | `07-governance-registry.md` | Move as canonical registry object list. |
| 544-563 | Namespace Pattern | `07-governance-registry.md` | Move as canonical namespace validation rule. |
| 564-579 | Permission Model | `07-governance-registry.md` | Move as canonical MVP permission set. |
| 580-596 | Access Decision Model | `07-governance-registry.md` | Move as canonical access decision model. Reference `08` for risk level meaning. |
| 597-608 | Environment Binding | `07-governance-registry.md` | Move policy meaning here. Reference `09` for storage-level environment field. |
| 609-618 | Control Plane Separation | `07-governance-registry.md`, `06-model-tool-access-gateway.md` | Keep canonical control-plane concept in `07`; reference gateway implementation in `06`. |
| 619-634 | Agentic Access Gateway | `06-model-tool-access-gateway.md` | Move as canonical gateway responsibility list. |
| 635-680 | Audit Events | `07-governance-registry.md` | Move as canonical audit schema, retention/access, and required event list. |
| 681-705 | Lineage | `07-governance-registry.md` | Move as canonical lineage requirement. Reference `09` for relational storage implementation. |
| 706-728 | Prototype Spec | `02-intake-contract.md` | Move as canonical Prototype Spec field list. |
| 729-762 | AI Risk Card | `08-risk-security-access.md` | Move risk factors, rubric, and AI Risk Card fields. Reference from `02`. |
| 763-825 | Release Governance | `12-release-cicd-rollback.md` | Move environments, promotion requirements, gates, and rollback. |
| 826-864 | Security Requirements | `08-risk-security-access.md` | Move secrets, auth, RBAC, and sensitive data handling. |
| 865-912 | Evaluation Requirements | `11-evaluation-feedback-loop.md` | Move evaluation pack, gates, dataset, and feedback loop. |
| 913-955 | Dashboard Requirements | `13-dashboard-business-value.md` | Move business and technical/governance dashboard views. |
| 956-976 | MVP Deliverables | `14-deliverables-roadmap-acceptance.md` | Move as canonical deliverables list. |
| 977-1026 | Phased Implementation Plan | `14-deliverables-roadmap-acceptance.md` | Move as canonical phase plan. Add references to module specs for each phase. |
| 1027-1050 | Acceptance Criteria | `14-deliverables-roadmap-acceptance.md` | Move as canonical MVP acceptance criteria. |
| 1051-1072 | Future Vision | `14-deliverables-roadmap-acceptance.md` | Move as post-MVP roadmap. |
| 1073-1080 | References | `README.md` or `14-deliverables-roadmap-acceptance.md` | Prefer `README.md` if references apply to the whole spec set; otherwise keep in `14`. |

## Cross-Reference Rules

Use short references instead of duplicating requirements.

Examples:

```md
For risk-level definitions and review expectations, see `08-risk-security-access.md`.
```

```md
For the canonical audit event schema and required event list, see `07-governance-registry.md`.
```

```md
For Supabase and MLflow storage boundaries, see `09-storage-evidence.md`.
```

Avoid this pattern:

```md
Medium-risk outputs require human review before business use...
```

outside of `08-risk-security-access.md`, unless it is a short summary with a clear "see canonical spec" reference.

## Important Duplication Hotspots

These areas currently appear in multiple conceptual places and should be deduplicated during the split:

1. Human review appears in the platform core, template specs, review UI, risk rubric, MCP principles, release gates, and evaluation checks.
2. Audit appears in the platform core, Supabase store, MCP tool calls, governance design, release gates, and dashboard.
3. Evaluation appears in architecture signals, Document Review capabilities, AI app contract, release gates, evaluation requirements, dashboard, and acceptance criteria.
4. Environment isolation appears in Supabase storage, governance environment binding, release governance, security, and dashboard.
5. Evidence chunk IDs appear in Document Review output, app contract, release gates, evaluation gates, and acceptance criteria.
6. Rollback appears in the problem statement, AI app contract, release governance, dashboard, deliverables, and acceptance criteria.
7. Supabase and MLflow responsibilities appear in building blocks, evaluation feedback, dashboard, deliverables, phases, and acceptance criteria.

The split should keep those concepts canonical in one file and reference them elsewhere.

## Recommended Migration Order

1. Create `docs/specs/platform/README.md`.
2. Create `00-platform-charter.md` so the MVP scope and non-goals are stable.
3. Create `01-system-architecture.md` as the shared component map.
4. Create interface specs next: `02-intake-contract.md`, `03-ai-app-contract.md`, and `06-model-tool-access-gateway.md`.
5. Create implementation capability specs: `04-document-review-assistant.md`, `05-template-blueprints.md`, `09-storage-evidence.md`, and `10-human-review-workflow.md`.
6. Create control and quality specs: `07-governance-registry.md`, `08-risk-security-access.md`, `11-evaluation-feedback-loop.md`, and `12-release-cicd-rollback.md`.
7. Create visibility and planning specs: `13-dashboard-business-value.md` and `14-deliverables-roadmap-acceptance.md`.
8. Add cross-references between specs.
9. Leave `docs/specs/platform_specs.md` in place during review.
10. After review, either archive the monolith or replace it with a short pointer to `docs/specs/platform/README.md`.

## Suggested Development Sequence After Split

The split should also make implementation order obvious:

1. Contracts first: `02`, `03`, `06`, `07`, `08`, `09`.
2. Working MVP app next: `04`, `10`, minimal `11`.
3. Release path next: `12`.
4. Dashboard and business value next: `13`.
5. Acceptance and roadmap checks continuously: `14`.

This sequence matches the current phased plan but gives engineers smaller modules to own.

## Acceptance Checks For The Split

The split is successful when:

1. Every original section from `platform_specs.md` has a target file.
2. No canonical requirement is duplicated in two files.
3. The Document Review Assistant remains the only fully runnable MVP app.
4. RAG and Structured Workflow remain explicitly labeled as starter blueprints only.
5. Claude-only model access remains the MVP model boundary.
6. Supabase remains the workflow/audit source of truth.
7. MLflow remains the AI behavior/evaluation evidence layer.
8. Audit event schema and required audit events have one canonical home.
9. Risk levels and human review expectations have one canonical home.
10. Release gates and rollback requirements have one canonical home.
11. `README.md` gives a clear reading order for engineers.
12. The old monolith is preserved until the split is reviewed.

## Notes

- This directory is not currently a Git repository, so the migration cannot be committed from this workspace unless Git metadata is added or the files are moved into a repository.
- `docs/specs/test-code.cpp` is empty and appears unrelated to the platform spec split.
- The current spec is coherent; the main issue is not content quality, but mixed ownership and repeated concepts across lifecycle, governance, runtime, and roadmap concerns.
