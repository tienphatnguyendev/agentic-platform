# Risk, Security, And Access

## Purpose

This spec owns the MVP implementation contract for AI Risk Cards, risk-level definitions, human review expectations by risk level, secrets, authentication, RBAC, and sensitive data controls.

The goal is to make each hardened internal AI app safe enough to run through `dev`, `staging_uat`, and `internal_production` without turning the MVP into a full enterprise security platform.

## MVP Boundary

### In Scope

- AI Risk Card schema and completion rules.
- Low, medium, and high risk classification.
- Human review and named approval requirements by risk level.
- Production SSO/RBAC requirements.
- Secrets and credential handling rules.
- Sensitive data handling for workflow records, traces, evidence, and audit logs.
- Environment-specific access behavior for `dev`, `staging_uat`, and `internal_production`.
- Runtime enforcement expectations that the gateway, app contract, registry, and release process can verify.

### Out Of Scope

- Full enterprise GRC workflow.
- Full data-loss-prevention platform.
- Formal regulatory control mapping.
- Automated identity lifecycle management.
- External customer access.
- Public internet-facing app security model.
- Multi-tenant SaaS security.
- Detailed database schema.
- Detailed secrets-manager implementation.

The MVP should still be designed so future phases can add these capabilities without weakening the app-level contract.

## Requirement Levels

| Phase label | Risk/security requirement | Required evidence |
|---|---|---|
| Phase 1 demo | Demo workflows avoid secrets in code, prompts, traces, audit metadata, and frontend clients; medium/high-risk demo outputs remain review-gated. | Sample run, secret-free configuration, and review record. |
| Phase 2 governed MVP | Every hardening candidate has a completed Risk Card for `staging_uat` and policy-verifiable review, access, and data controls. | Risk Card version, reviewer signoff, policy version, and `staging_uat` access evidence. |
| Production gate | Internal production requires an approved production Risk Card linked to an approved AI App Contract, SSO/RBAC, named owners, audit coverage, and fail-closed access checks. | Approved production Risk Card, release record, SSO/RBAC evidence, and audit coverage evidence. |

## AI Risk Card Requirement

Each hardened app requires an AI Risk Card before `staging_uat`.

The Risk Card becomes production-ready only when it is complete, approved, versioned, linked to the AI App Contract, and registered as a governed asset.

### Risk Card Lifecycle

The Risk Card follows the canonical Governed Asset Lifecycle in `07-governance-registry.md`. Risk Cards use these states: `draft`, `ready_for_uat`, `approved_for_production`, `superseded`. Risk Cards do not use `deprecated` or `retired`; an old card stays linked for lineage as `superseded`.

Risk-Card-specific transition rules:

- A Risk Card cannot move to `approved_for_production` until risk level, review requirement, access policy, owners, rollback owner, and release approver are complete and approved.
- Superseding a Risk Card creates a new version; the previous version remains queryable for audit.

### Completion Rules

A Risk Card is complete for `staging_uat` when:

- risk level is assigned
- data sensitivity is identified
- user group is identified
- failure impact is described
- model route requirement is identified
- tool access requirement is identified
- write-action requirement is identified
- human review requirement is identified
- source/evidence requirement is identified
- business owner and technical owner are named

A Risk Card is complete for internal production when:

- `staging_uat` completeness is satisfied
- risk level is approved
- production user groups are identified
- production SSO/RBAC requirement is satisfied
- production model route is approved
- production MCP tool access is approved where applicable
- human review flow is working where required
- named approval is assigned for high-risk apps and write actions
- rollback owner is named
- release approver is named
- audit events are enabled for risk, access, review, policy, and release actions

## Risk Classification Model

Risk level should be assigned using four required factors:

- data sensitivity
- failure impact
- tool access level
- human review need

The highest material factor should drive the final app risk level. For example, a workflow that uses low-sensitivity data but can write to a production business system is high risk because the write-action factor dominates.

### Classification Factors

| Factor | Low | Medium | High |
|---|---|---|---|
| Data sensitivity | Internal non-sensitive text or sample data | Business-sensitive internal documents or operational data | Regulated, confidential, personal, financial, legal, compliance, or highly restricted data |
| Failure impact | Minor inconvenience or easy manual correction | Operational delay, incorrect business recommendation, or reviewer rework | Financial, legal, compliance, customer, production, or material business impact |
| Tool access level | No tools or read-only access to low-sensitivity sources | Read-only access to business systems, policies, documents, or structured records | Write actions, production system changes, broad document access, or sensitive system access |
| Human review need | Optional feedback | Required before business use | Required with named approval before production use or before execution of sensitive/write actions |

### Default Classification Rules

- Write-action tools are high risk unless explicitly approved as a constrained lower-risk exception by the risk reviewer.
- Production decision-support workflows are high risk when users may reasonably treat the output as authoritative for financial, legal, compliance, or customer-impacting decisions.
- Business-sensitive document workflows are at least medium risk.
- Workflows using regulated, confidential, personal, financial, legal, or compliance data are high risk unless the Risk Card documents why the app is only using de-identified or synthetic data.
- Workflows without a completed Risk Card cannot be promoted to `staging_uat`, and workflows without an approved production Risk Card cannot be promoted to `internal_production`.
- If risk level cannot be determined, production execution must be denied.

## Risk Level Rubric

| Risk level | Meaning | Review expectation | Production requirement |
|---|---|---|---|
| Low | Internal non-sensitive text, read-only behavior, and low consequence if output is wrong | Human feedback optional unless the app Risk Card requires review | SSO/RBAC, audit events, approved model route, and owner metadata required |
| Medium | Business-sensitive documents, structured outputs, or outputs used in operational decisions | Human review required before business use | Reviewer group, review storage, evidence display, approved access policy, and release approval required |
| High | Regulated or sensitive data, financial/legal/compliance impact, write actions, or production decision support | Human review and named approval required before production use | Risk reviewer, named approver, fail-closed access policy, stricter audit, rollback owner, and release approver required |

## Human Review And Named Approval

Human review requirements are determined by risk level and use case.

- Low-risk outputs may be used without mandatory review unless the Risk Card requires review.
- Medium-risk outputs require human review before business use.
- High-risk outputs require human review and named approval before production use.
- Production write actions require explicit reviewer confirmation before execution.
- High-risk write actions require named approval before production use and explicit reviewer confirmation at runtime.

For medium-risk and high-risk workflows, generated outputs may be stored for review but must not be exported, downstreamed, used as accepted business results, or used to trigger write actions until the required review status is approved. High-risk workflows must also capture named approval where required by the Risk Card.

Human review UI behavior and review actions live in `10-human-review-workflow.md`. This spec owns when review is required.

### Review Policy Requirements

Each Risk Card must define:

- whether review is required
- reviewer role or group
- approval condition
- rejection condition
- correction capture requirement
- named approver where required
- whether reviewed outputs can become evaluation examples

For medium-risk and high-risk apps, the gateway and app contract must be able to verify that a review policy exists before production execution.

## Sensitive Data Declaration

The Risk Card is the single declaration of which output and payload fields are sensitive for a given app. Enforcement happens at the gateway and storage write paths (see `06-model-tool-access-gateway.md` and `09-storage-evidence.md`); this spec owns the declaration.

### Declaration Fields

For each app, the Risk Card declares zero or more sensitive-field entries with:

| Field | Meaning |
|---|---|
| `field_path` | Dotted path into the structured output, request payload, or tool input/output that this rule covers. Example: `extracted_fields[*].value`, `findings[*].description`. |
| `redaction_level` | One of `redact_to_marker`, `reference_only`, or `drop`. |
| `allow_in_audit_metadata` | Boolean. Default `false`. |
| `allow_in_mlflow_traces` | Boolean. Default `false`. |
| `allow_in_dashboard_metrics` | Boolean. Default `false`. |
| `allow_in_evaluation_exports` | Boolean. Default `false`; if true, requires dataset-owner approval per `11-evaluation-feedback-loop.md`. |
| `notes` | Optional reviewer-readable rationale. |

### Redaction Levels

| Level | Behavior |
|---|---|
| `redact_to_marker` | Replace the value with a deterministic marker (for example, `[redacted:field_name]`) before logging or persistence. |
| `reference_only` | Store a reference (chunk ID, document ID, hash) instead of the raw value. |
| `drop` | Remove the field entirely from the persisted record. |

### Enforcement Responsibilities

- The gateway applies the declaration to inbound payloads, outbound model/tool inputs, audit metadata, and any MLflow trace metadata it observes. See `06-model-tool-access-gateway.md`.
- Apps and templates that write directly to MLflow, dashboard metrics, or evaluation exports must apply the same declaration before writing. See `09-storage-evidence.md`.
- A missing declaration for a sensitive field is treated as "deny by default": the gateway and storage layer must redact unknown sensitive-pattern matches rather than persist them.

## AI Risk Card Template

Use this template for each hardened app.

```yaml
risk_card:
  card_id:
  card_version:
  status:
  app_namespace:
  linked_prototype_spec:
  linked_ai_app_contract:
  environment:

classification:
  risk_level:
  data_sensitivity:
  failure_impact:
  tool_access_level:
  human_review_need:
  classification_rationale:
  risk_reviewer:
  approved_at:

owners:
  business_owner:
  technical_owner:
  rollback_owner:
  release_approver:
  named_approver:

access:
  production_sso_required: true
  allowed_user_groups:
  required_permissions:
  model_route_requirement:
  mcp_tool_access_requirement:
  write_action_requirement:
  environment_access_notes:

review:
  human_review_required:
  reviewer_group:
  named_approval_required:
  approval_condition:
  rejection_condition:
  correction_capture_required:
  evaluation_example_marking_allowed:

evidence:
  source_evidence_required:
  evidence_type:
  document_chunk_ids_required:
  source_display_requirement:
  trace_redaction_requirement:

security:
  secret_handling_notes:
  sensitive_data_controls:
  sensitive_data_declarations:  # see Sensitive Data Declaration section
  additional_audit_requirements:  # canonical event catalog is in 07-governance-registry.md
  retention_notes:

release:
  production_readiness_notes:
  rollback_notes:
  approval_record:
```

The Risk Card must not contain secrets, raw credentials, private keys, service tokens, or sensitive payload examples that are not required for review.

## Authentication

Internal production apps require SSO/RBAC.

`dev` and `staging_uat` can use simpler access during early testing, but production must enforce proper internal access control.

SSO answers who the user is. RBAC answers what the user can do.

### Environment Authentication Rules

| Environment | Authentication requirement |
|---|---|
| `dev` | Local or lightweight internal authentication is acceptable for early testing, but production credentials and production data must not be exposed. |
| `staging_uat` | Authenticated internal users or approved reviewer groups are required for UAT data and review actions. |
| `internal_production` | SSO is required. User identity must be available to the app, gateway, registry, review workflow, audit events, and dashboard. |

## RBAC

Production RBAC must map authenticated users or groups to the canonical MVP permissions in `07-governance-registry.md`:

- Browse
- Use App
- Use Model Route
- Execute Tool
- Review Output
- Confirm Write Action
- Approve Risk
- Edit
- Approve Release
- Admin

### Minimum Role Mapping

| User group | Minimum permissions |
|---|---|
| Business user | Browse and Use App for authorized apps |
| Business reviewer / domain expert | Browse, Use App, and Review Output for authorized workflows |
| Business owner | Browse, Use App, Review Output where applicable, and approval visibility for owned apps |
| Technical owner | Browse, Use App, Edit, release-readiness visibility, and audit visibility for owned apps |
| Release approver | Browse and Approve Release for assigned apps |
| Risk reviewer | Browse, Approve Risk for assigned Risk Cards, and view relevant audit events |
| Platform admin | Admin plus access to policy, permission, owner, registry, and audit management |

Access decisions must consider:

```text
actor + app + environment + asset + action + risk level + policy version
```

The gateway enforcement details live in `06-model-tool-access-gateway.md`. Permission names, governed assets, and audit schema live in `07-governance-registry.md`.

## Secrets

Secrets must stay outside the codebase.

Do not store these in Git, prompts, specs, Risk Cards, app contracts, traces, audit metadata, Streamlit clients, browser clients, or generated artifacts:

- Claude API keys
- Supabase service keys
- MCP credentials
- service tokens
- document storage secrets
- CRM/API tokens
- private keys
- webhook signing secrets
- database passwords

### Secret Handling Rules

- Runtime secrets must come from environment-managed secrets or an approved secrets manager.
- Production secrets must be separate from `dev` and `staging_uat` secrets.
- Apps and templates must call the gateway or approved backend services, not provider SDKs with app-owned credentials.
- Users, reviewers, prompts, and frontend clients must never receive raw provider credentials.
- Secret values must not be logged to Supabase, MLflow, application logs, audit events, or dashboard metrics.
- If a request contains a value that looks like a secret, the platform should block or redact it before logging or sending it to a model or tool.
- Credential rotation mechanics are out of scope for the MVP, but the platform must not prevent rotation by hard-coding secrets.

## Sensitive Data Handling

The MVP should include sensitive data handling from day one.

Minimum controls:

- avoid storing unnecessary sensitive data in traces
- mask or redact sensitive fields before sending to MLflow where needed
- store sensitive payloads by reference where practical
- restrict document access by environment and user role
- keep audit logs for sensitive workflow actions
- require human review for high-risk outputs
- keep production data, documents, prompts, tools, and credentials isolated from `dev` and `staging_uat` unless explicitly allowed by policy

### Data And Evidence Rules

- Supabase is the workflow and audit source of truth.
- MLflow stores AI behavior and evaluation evidence, not unrestricted business payloads.
- Document workflows should preserve evidence links using document chunk IDs instead of copying full sensitive document text into every record.
- Audit events should record who acted, what action occurred, which policy governed the action, and the outcome without storing unnecessary raw sensitive content.
- Dashboard metrics should aggregate sensitive workflow data where possible.
- Exported evaluation examples must respect the Risk Card's sensitive data controls.

Storage and trace boundaries live in `09-storage-evidence.md`.

## Environment-Specific Access Behavior

| Environment | Access behavior |
|---|---|
| `dev` | Allows mock/sample data, test prompts, low-risk tools, and explicit dev policies. Production secrets, documents, and write-action tools are not allowed by default. |
| `staging_uat` | Allows approved UAT data, approved reviewer access, evaluation traces, and staging-approved model/tool policies. Production access is not allowed unless explicitly permitted by policy. |
| `internal_production` | Requires production-approved app contract, Risk Card, prompt version, model route, tool policy, SSO/RBAC, owners, audit events, release approval, and rollback path. Missing policy data must deny execution. |

## Runtime Enforcement Expectations

The app contract, governance registry, gateway, review workflow, and release process must be able to enforce or verify this spec.

### Required Runtime Checks

Before production execution, the platform must verify:

- the app has an approved production Risk Card
- the app has an approved AI App Contract
- the actor is authenticated through production SSO
- the actor has required permissions for the app, asset, action, and environment
- the requested model route is approved for the app, environment, prompt version, and risk level
- requested MCP tools are approved for the app, environment, action, and risk level
- required human review policy exists for medium-risk and high-risk workflows
- required named approval exists for high-risk apps and production write actions
- sensitive data controls are configured where required
- audit event emission is enabled

Production runtime checks must fail closed. A denied request must not fall back to direct provider SDK calls, local credentials, personal keys, or ungoverned tools.

## Audit And Security Events

Audit events are defined canonically in `07-governance-registry.md`. This spec requires audit coverage for risk, access, review, and sensitive workflow actions.

### Required Event Coverage

The MVP must emit or preserve audit events for:

- Risk Card created, updated, approved, superseded
- risk level changed
- permission updated
- policy updated
- model called
- MCP tool called
- policy denied
- output generated
- human review approved, rejected, or corrected
- write action proposed, confirmed, rejected, or executed where write tools are enabled
- app promoted to `staging_uat` or production
- rollback triggered

Event names should stay aligned with the broader audit event catalog in `07-governance-registry.md`. If the MVP keeps a smaller event taxonomy, risk/security-specific events may be represented as `metadata.action` under the nearest canonical audit event type.

Audit payloads must include environment, actor ID, asset namespace, action, outcome, workflow run ID where applicable, trace ID where applicable, risk level where applicable, and policy version where applicable.

Audit payloads must not include raw secrets or unnecessary sensitive payload content.

## Risk-Specific Readiness Items

Canonical home: `12-release-cicd-rollback.md`. That spec owns the full production readiness checklist. This section lists only the items that are risk- and security-specific. Release engineers must consult `12-release-cicd-rollback.md` for the complete checklist.

Risk-specific items the release-process verification must include:

- AI Risk Card approved for production
- risk level assigned and justified
- required permissions mapped to user groups
- write-action tools disabled or explicitly approved with confirmation flow
- named approval configured for high-risk apps
- sensitive data controls configured (see Sensitive Data Declaration above)
- trace redaction configured where needed

## MVP Acceptance Criteria

This spec is satisfied for MVP when:

1. Every hardened app has a completed Risk Card before `staging_uat`.
2. Every production app has an approved production Risk Card linked to its AI App Contract.
3. Risk level is assigned using data sensitivity, failure impact, tool access level, and human review need.
4. Medium-risk outputs require human review before business use.
5. High-risk outputs require human review and named approval before production use.
6. Production write actions require explicit reviewer confirmation before execution.
7. Production apps require SSO/RBAC.
8. Production access decisions consider actor, app, environment, asset, action, risk level, and policy version.
9. Secrets are not stored in Git, prompts, specs, Risk Cards, app contracts, MLflow traces, audit metadata, or frontend clients.
10. Sensitive payloads are redacted or stored by reference where practical.
11. Production execution fails closed when required risk, access, review, policy, or credential data is missing.
12. Risk, access, review, policy, model, tool, release, and rollback actions are auditable.

## Related Specs

- Intake fields and Prototype Spec: `02-intake-contract.md`
- Standard app contract: `03-ai-app-contract.md`
- Model and tool access gateway: `06-model-tool-access-gateway.md`
- Governance permissions and audit access: `07-governance-registry.md`
- Storage and trace evidence: `09-storage-evidence.md`
- Human review UI workflow: `10-human-review-workflow.md`
- Release approval gates: `12-release-cicd-rollback.md`
