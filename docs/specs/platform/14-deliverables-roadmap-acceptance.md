# Deliverables, Roadmap, And Acceptance

## Required MVP Deliverables

1. One working document-review demo app.
2. One reusable template repo.
3. Two starter template blueprints:
   - Internal Knowledge/RAG Assistant
   - Structured Workflow Assistant
4. Lightweight governance registry.
5. Simple Streamlit/admin dashboard.
6. Supabase operational store.
7. MLflow trace/evaluation layer.
8. CI/CD path using GitHub Actions.
9. Dockerized app package ready for managed container/app-service deployment.
10. `dev -> staging_uat -> internal_production` release path.
11. Production readiness checklist.
12. Future vision from MVP hardening path to enterprise agentic platform.

## Phased Implementation Plan

### Phase 1: Demo + Template

Objective: Prove the platform pattern with one document-review demo.

Deliverables:

- document review template
- FastAPI backend
- Streamlit review UI
- approved Claude-only model access path
- structured output schema
- source/evidence display
- human review actions
- Supabase workflow storage
- MLflow trace logging

### Phase 2: Governance + CI/CD

Objective: Add controlled release and governance discipline.

Deliverables:

- Prototype Spec
- AI Risk Card
- lightweight registry
- policy-as-configuration
- audit events
- CI/CD pipeline
- `dev`/`staging_uat`/`internal_production` release flow
- production readiness checklist
- rollback support

### Phase 3: Dashboard + Evaluation Loop

Objective: Make business value and AI quality visible.

Deliverables:

- business dashboard
- technical/governance dashboard
- evaluation pack
- small evaluation dataset
- human feedback capture
- MLflow evaluation run tracking
- feedback-to-evaluation loop

## Phase Evidence Model

| Phase label | Success evidence | Not sufficient for |
|---|---|---|
| Phase 1 demo | Local Docker run of the Document Review Assistant, sample profile workflow, structured output validation, source/evidence display, human review action, Supabase workflow record, and MLflow trace metadata. | Governed `staging_uat` or internal production claims. |
| Phase 2 governed MVP | Completed intake record, completed Prototype Spec, completed AI Risk Card for `staging_uat`, AI App Contract ready for UAT, governed registry entries, approved `staging_uat` policy version, evaluation run ID, audit events, and UAT reviewer evidence. | Internal production readiness. |
| Production gate | Approved production AI App Contract, approved production AI Risk Card, release record, production policy version, SSO/RBAC evidence, passing hard evaluation gates, audit coverage evidence, rollback drill evidence, release approver record, and named owners. | Future enterprise-only capabilities such as full self-service portal, marketplace, or Kubernetes-first operations. |

## Acceptance Criteria

The MVP is successful when the phase-appropriate evidence proves that:

1. Phase 1 demo: a user can run the Document Review Assistant locally from the Docker runtime using a sample profile.
2. Phase 1 demo: the app uses the reusable document-review core rather than a one-off implementation.
3. Phase 1 demo: the app enforces the 50 MB per-file upload limit.
4. Phase 1 demo: unsupported file types, unknown profiles, and invalid structured outputs fail safely before business approval.
5. Phase 1 demo: evidence/source display uses document chunk IDs.
6. Phase 1 demo: workflow truth is stored in Supabase and AI behavior evidence is logged in MLflow.
7. Phase 1 demo: reviewers can approve, reject, correct, request correction, comment, and mark evaluation examples without changing the underlying business decision.
8. Phase 2 governed MVP: a Claude prototype can be converted into a governed hardening candidate through a completed intake record and Prototype Spec.
9. Phase 2 governed MVP: the app has a completed AI Risk Card for `staging_uat`, an AI App Contract ready for UAT, assigned business and technical owners, and governed registry entries.
10. Phase 2 governed MVP: model, tool, data/document, review, evaluation, audit, and release policies are versioned and linked to the workflow or release record.
11. Phase 2 governed MVP: starter blueprints demonstrate reusable structure through blueprint artifacts, not full runnable-app acceptance.
12. Production gate: internal production promotion requires an approved production AI App Contract, approved production AI Risk Card, release record, owner approvals, SSO/RBAC, passing hard evaluation gates, audit coverage evidence, and rollback evidence.
13. Production gate: the app can move through `dev`, `staging_uat`, and `internal_production` without reusing production assets in lower environments unless policy explicitly allows it.
14. Production gate: the app can restore the previous known-good production configuration within the rollback target using tested rollback evidence.
15. Production gate: the dashboard shows both business value and technical/governance health using defined metric sources and time windows.
16. Production gate: the platform pattern can be reused for another Claude-first prototype by producing a second intake package and AI App Contract scaffold; production deployment of a second app is not required for MVP acceptance.

## Future Vision

After the MVP proves adoption and safe reuse, the platform can evolve toward a full enterprise agentic platform.

Future capabilities may include:

- full self-service intake portal
- full governed AI asset catalog
- MCP tool marketplace
- advanced policy engine
- advanced visual lineage graph
- advanced guardrails
- A/B testing and canary releases
- deeper CI/CD quality gates
- production monitoring automation
- fine-tuning workflows
- self-hosted model governance
- multi-agent orchestration patterns
- cross-workflow reusable tool ecosystem

## Related Specs

- Platform scope and non-goals: `00-platform-charter.md`
- Runnable MVP app: `04-document-review-assistant.md`
- Starter template blueprints: `05-template-blueprints.md`
- Release and rollback: `12-release-cicd-rollback.md`
- Dashboard and business value: `13-dashboard-business-value.md`
