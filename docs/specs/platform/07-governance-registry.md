# Governance Registry

## Purpose

The governance control plane is inspired by Databricks Unity Catalog patterns, but it is not a full Databricks implementation.

The platform borrows governance ideas from Databricks Unity Catalog and Unity AI Gateway. It does not attempt to recreate Databricks.

Everything important in the agentic platform should become a governed asset.

## MVP Implementation Boundary

Start with:

- lightweight registry
- metadata records
- approval workflow
- policy-as-configuration
- audit events
- lineage links
- simple dashboard view

Do not start with:

- full catalog UI
- complex policy engine
- enterprise marketplace
- full visual lineage graph

## Requirement Levels

| Phase label | Governance requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The runnable Document Review demo emits basic audit events and uses stable app, workflow run, trace, prompt, and environment identifiers. | Supabase workflow/audit records and MLflow trace links for a sample run. |
| Phase 2 governed MVP | Intake records, Risk Cards, AI App Contracts, prompts, model routes, policies, evaluation sets, and releases are registered as governed assets. | Registry records with owner, namespace, environment, status, and policy version links. |
| Production gate | Production execution, review, release, and rollback decisions are enforceable from governed assets, scoped permissions, approved policies, and canonical audit events. | Approved production registry records, audit coverage evidence, and release record links. |

## Governed Agentic Assets

The MVP governance registry should live in Supabase and be exposed through the FastAPI/admin UI.

The governance registry should track:

- Claude prototype
- intake record
- Prototype Spec
- AI Risk Card
- AI App Contract
- prompt version
- reusable template
- internal app
- approved Claude-only model route
- approved MCP tool
- document or knowledge source
- evaluation set
- MLflow trace
- human review
- release version
- access policy
- policy version

## Namespace Pattern

Borrow the three-level namespace idea and adapt it to agentic workflows.

The namespace format is a hard validation rule for governed assets:

```text
domain.workflow.asset
```

Examples:

```text
fund_ops.investor_onboarding.document_review_app
fund_ops.investor_onboarding.subscription_doc_prompt_v3
fund_ops.investor_onboarding.kyc_policy_search_tool
legal.contract_review.risk_clause_extraction_prompt_v1
hr.internal_knowledge.employee_policy_rag_app
```

## Permission Model

Permissions should be action-based.

### MVP Permissions

| Permission | Meaning |
|---|---|
| Browse | Can discover metadata |
| Use App | Can run an authorized internal app |
| Use Model Route | Can use an approved Claude route through an authorized app |
| Execute Tool | Can call an approved MCP tool through an authorized app |
| Review Output | Can approve, reject, correct, comment on, or request changes to AI outputs |
| Confirm Write Action | Can confirm or reject a proposed write action |
| Approve Risk | Can approve risk classification and Risk Card production readiness |
| Edit | Can modify spec, prompt, or workflow config |
| Approve Release | Can approve promotion to production |
| Admin | Can manage policies, owners, and access |

Legacy references to `Use` should be interpreted as `Use App` unless the text explicitly refers to a model route. Legacy references to `Review` should be scoped to the asset and action, not treated as permission to approve every review-like activity.

## Access Decision Model

Access should not depend on user role alone.

Access decisions should consider:

```text
actor + app + environment + asset + action + risk level + policy version
```

Example:

```text
An app in `staging_uat` can use a policy lookup tool with sampled UAT data,
but cannot use a production write-action CRM tool without approval.
```

Risk-level definitions live in `08-risk-security-access.md`.

## Environment Binding

Different environments have different allowed access.

| Environment | Allowed access |
|---|---|
| `dev` | mock/sample data, test prompts, low-risk tools |
| `staging_uat` | UAT data, approved reviewers, evaluation set |
| `internal_production` | approved data sources, approved MCP tools, production prompt versions, named owners |

The MVP should use logical environment isolation first. Every environment-scoped record must identify its environment, and policies must prevent production assets, prompts, tools, and documents from being used by `dev` or `staging_uat` apps unless explicitly allowed.

Storage-level environment fields are described in `09-storage-evidence.md`.

Canonical environment promotion and release gates live in `12-release-cicd-rollback.md`.

## Control Plane Separation

The platform should separate three control planes:

1. Model Access Control
2. Tool Access Control
3. Data/Document Access Control

These can be implemented lightly in the MVP through registry metadata and policy-as-configuration.

Gateway implementation responsibilities live in `06-model-tool-access-gateway.md`.

## Audit Events

Audit events are mandatory for important platform actions.

### Minimum Audit Event Schema

Each audit event should include:

- event ID
- event type
- timestamp
- actor ID
- environment
- app namespace where applicable
- asset namespace
- action
- outcome
- policy version where applicable
- workflow run ID where applicable
- trace ID where applicable
- risk level where applicable
- metadata

### Audit Retention And Access

MVP audit retention should default to one year unless internal policy requires longer retention.

Global audit access is limited to platform admins. Technical owners may view audit events for owned apps and assigned assets. Risk reviewers may view audit events for assigned Risk Cards, high-risk review scope, and approved investigations. Business reviewers may view review history for workflows they are authorized to review, but not global platform audit logs.

Break-glass audit access must be granted by policy, time-limited where practical, and auditable as its own access event.

### Required Audit Events

This is the canonical MVP event catalog. Domain specs may use more specific names only when they map to one of these canonical event types or declare a stable `metadata.action`.

| Canonical event type | Required for | Example `metadata.action` values |
|---|---|---|
| `intake.created` | Phase 2 governed MVP | submitted |
| `intake.status_changed` | Phase 2 governed MVP | triaged, needs_clarification, risk_review, approved_for_hardening, deferred, rejected |
| `prototype_spec.updated` | Phase 2 governed MVP | created, updated, completed |
| `risk_card.updated` | Phase 2 governed MVP | created, updated, approved_for_production, superseded |
| `risk_level.changed` | Phase 2 governed MVP | assigned, changed |
| `app_contract.updated` | Phase 2 governed MVP | created, ready_for_uat, approved_for_production, deprecated, retired |
| `app.created` | Phase 1 demo | created |
| `app.updated` | Phase 2 governed MVP | configuration_changed, review_profile.created, review_profile.updated |
| `app.promoted_to_staging` | Phase 2 governed MVP | promoted_to_staging_uat |
| `app.promoted_to_production` | Production gate | promoted_to_internal_production |
| `app.rollback_triggered` | Production gate | rollback_triggered, rollback_completed, rollback_failed |
| `model.called` | Phase 1 demo | called, failed |
| `mcp_tool.called` | Phase 2 governed MVP | called, denied, failed |
| `policy.updated` | Phase 2 governed MVP | created, approved, superseded, denied, requires_human_confirmation |
| `permission.updated` | Phase 2 governed MVP | granted, revoked, break_glass_granted, break_glass_expired |
| `document.updated` | Phase 1 demo | uploaded, upload_validation_failed, text_extraction_completed, text_extraction_failed, chunking_completed, chunking_failed |
| `document.retrieved` | Phase 1 demo | chunk_retrieved, source_retrieved |
| `output.generated` | Phase 1 demo | generated, generation_failed, validation_failed |
| `human_review.updated` | Phase 1 demo | approved, rejected, correction_requested, corrected, commented |
| `evaluation.example_marked` | Phase 1 demo | marked, rejected_as_candidate, promoted_to_dataset |
| `evaluation.run_completed` | Phase 2 governed MVP | passed, failed, warning |
| `write_action.updated` | Phase 2 governed MVP | proposed, confirmation_required, confirmed, rejected, expired, executed, execution_failed |
| `prompt.version_changed` | Phase 2 governed MVP | created, approved, changed |
| `release.updated` | Production gate | release_record_created, release_approved, release_blocked |

When a domain spec lists a more specific event name, implementation should store the nearest canonical event type and preserve the domain action in `metadata.action`.

## Governed Asset Lifecycle

Most governed assets share a common lifecycle. Define the lifecycle states once here; individual asset specs declare which states they use and add asset-specific notes.

### Canonical Lifecycle States

| State | Meaning |
|---|---|
| `draft` | The asset is being authored. It is not yet usable in `staging_uat` or production. |
| `ready_for_uat` | Required fields are complete enough for `staging_uat` validation. |
| `approved_for_production` | Owners, reviewers, and required approvals are recorded. The asset can be referenced by a production release record. |
| `deprecated` | The asset is still visible for lineage, audit, or rollback, but is no longer the active production version. |
| `superseded` | A newer version replaces this asset. The superseded version remains available for lineage and audit. |
| `retired` | The asset is no longer available for normal use. Records remain for retention and audit. |

### Allowed Transitions

```text
draft -> ready_for_uat -> approved_for_production -> deprecated -> retired
                                                  -> superseded
```

Emergency rollback may restore a previously `approved_for_production` asset only through the release and rollback process in `12-release-cicd-rollback.md`.

### Per-Asset Application

Not every asset uses every state. Each asset's spec declares its applicable states:

| Asset | Applicable states |
|---|---|
| AI App Contract | `draft`, `ready_for_uat`, `approved_for_production`, `deprecated`, `retired` |
| AI Risk Card | `draft`, `ready_for_uat`, `approved_for_production`, `superseded` |
| Prompt Version | `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired` |
| Review Profile Version | `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired` |
| Evaluation Pack Version | `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired` |

### Lifecycle Audit Emission

Every lifecycle transition must emit an audit event using the nearest canonical event type from the catalog above. The transition value goes in `metadata.action`. See the Domain-Action Reference Table at the end of this spec for the exact mapping per asset type.

## Lineage

Lineage is a first-class MVP requirement, even if the first version uses metadata links instead of a full graph UI.

The MVP lineage implementation should use relational metadata links in Supabase, not a graph database or visual lineage graph.

The platform should track:

```text
Claude prototype
  -> intake record
  -> Prototype Spec
  -> AI Risk Card
  -> selected template
  -> AI App Contract
  -> prompt version
  -> approved Claude route
  -> MCP tool calls
  -> retrieved documents/data
  -> structured output
  -> human review
  -> evaluation run
  -> release version
  -> evaluation dataset update
```

## Acceptance Criteria

This spec is satisfied when:

- Phase 1 demo records include stable app namespace, environment, workflow run ID, trace ID, and canonical audit events.
- Phase 2 governed MVP records include Intake Record, Prototype Spec, AI Risk Card, AI App Contract, policy version, evaluation set, and release metadata as governed assets.
- Production gate decisions can be reconstructed from approved governed assets, scoped permissions, policy version, and canonical audit events.
- Access checks use `actor + app + environment + asset + action + risk level + policy version`.
- Audit access is scoped by assignment or ownership except for platform-admin global access and audited break-glass exceptions.

## Domain-Action Reference Table

This appendix maps every dotted audit-event name used by domain specs (`03`, `04`, `06`, `10`) to its canonical event type and the value that goes in `metadata.action`. Domain specs reference this table; do not duplicate mappings inline.

| Domain name (as used in `03`, `04`, `06`, `10`) | Canonical event type | `metadata.action` value |
|---|---|---|
| `app.configuration_changed` | `app.updated` | `configuration_changed` |
| `review_profile.created` | `app.updated` | `review_profile.created` |
| `review_profile.updated` | `app.updated` | `review_profile.updated` |
| `document.uploaded` | `document.updated` | `uploaded` |
| `document.upload_validation_failed` | `document.updated` | `upload_validation_failed` |
| `document.text_extraction_completed` | `document.updated` | `text_extraction_completed` |
| `document.text_extraction_failed` | `document.updated` | `text_extraction_failed` |
| `document.chunking_completed` | `document.updated` | `chunking_completed` |
| `document.chunking_failed` | `document.updated` | `chunking_failed` |
| `document.retrieved` (chunk) | `document.retrieved` | `chunk_retrieved` |
| `document.retrieved` (source) | `document.retrieved` | `source_retrieved` |
| `output.generated` | `output.generated` | `generated` |
| `output.generation_failed` | `output.generated` | `generation_failed` |
| `output.validation_failed` | `output.generated` | `validation_failed` |
| `human_review.approved` | `human_review.updated` | `approved` |
| `human_review.rejected` | `human_review.updated` | `rejected` |
| `human_review.correction_requested` | `human_review.updated` | `correction_requested` |
| `human_review.corrected` | `human_review.updated` | `corrected` |
| `human_review.commented` | `human_review.updated` | `commented` |
| `evaluation.example_marked` (marked) | `evaluation.example_marked` | `marked` |
| `evaluation.example_marked` (rejected) | `evaluation.example_marked` | `rejected_as_candidate` |
| `evaluation.example_marked` (promoted) | `evaluation.example_marked` | `promoted_to_dataset` |
| `model.called` (success) | `model.called` | `called` |
| `model.called` (failure) | `model.called` | `failed` |
| `mcp_tool.called` (success) | `mcp_tool.called` | `called` |
| `mcp_tool.called` (denied) | `mcp_tool.called` | `denied` |
| `mcp_tool.called` (failure) | `mcp_tool.called` | `failed` |
| `policy.denied` | `policy.updated` | `denied` |
| `policy.requires_human_confirmation` | `policy.updated` | `requires_human_confirmation` |
| `write_action.proposed` | `write_action.updated` | `proposed` |
| `write_action.confirmation_required` | `write_action.updated` | `confirmation_required` |
| `write_action.confirmed` | `write_action.updated` | `confirmed` |
| `write_action.rejected` | `write_action.updated` | `rejected` |
| `write_action.expired` | `write_action.updated` | `expired` |
| `write_action.executed` | `write_action.updated` | `executed` |
| `write_action.execution_failed` | `write_action.updated` | `execution_failed` |
| `prompt.version_changed` (created) | `prompt.version_changed` | `created` |
| `prompt.version_changed` (approved) | `prompt.version_changed` | `approved` |
| `prompt.version_changed` (changed) | `prompt.version_changed` | `changed` |
| `risk_card.updated` (created) | `risk_card.updated` | `created` |
| `risk_card.updated` (approved_for_production) | `risk_card.updated` | `approved_for_production` |
| `risk_card.updated` (superseded) | `risk_card.updated` | `superseded` |
| `app_contract.updated` (lifecycle transitions) | `app_contract.updated` | `draft`, `ready_for_uat`, `approved_for_production`, `deprecated`, `retired` |

## Related Specs

- Intake records and Prototype Spec: `02-intake-contract.md`
- Standard app contract: `03-ai-app-contract.md`
- Document Review Assistant audit events: `04-document-review-assistant.md`
- Model and tool access gateway audit events: `06-model-tool-access-gateway.md`
- Risk Card lifecycle and access policy: `08-risk-security-access.md`
- Storage and evidence boundary: `09-storage-evidence.md`
- Human review workflow audit events: `10-human-review-workflow.md`
- Evaluation runs and dataset events: `11-evaluation-feedback-loop.md`
- Release and rollback events: `12-release-cicd-rollback.md`
- Dashboard audit-coverage metric: `13-dashboard-business-value.md`
