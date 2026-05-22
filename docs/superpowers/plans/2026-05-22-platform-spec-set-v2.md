# Platform Spec Set v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply all edits from `docs/superpowers/specs/2026-05-22-platform-spec-set-v2-design.md` to the platform spec set under `docs/specs/platform/` so it resolves the 10 issues from the review without changing scope, phase model, or non-goals.

**Architecture:** Spec-edit-only plan. No code. Each task targets one file and consists of a small number of focused Edit operations followed by `grep` verification. [07-governance-registry.md](../../specs/platform/07-governance-registry.md) is edited first because every other spec links into its new sections.

**Tech Stack:** Plain markdown. Verification via `grep` on the working tree.

**Note on git:** This workspace is not currently a git repo. Steps that reference `git add`/`git commit` are optional — skip them if `git status` errors. If you want to track changes, run `git init` once before Task 1.

---

## File Structure

All edits are to existing files. No new spec files are created in this pass. One new design doc was written during brainstorming (`docs/superpowers/specs/2026-05-22-platform-spec-set-v2-design.md`) and is referenced here, not modified.

Files modified, in order:

1. `docs/specs/platform/07-governance-registry.md` — foundational additions everyone else links to
2. `docs/specs/platform/08-risk-security-access.md`
3. `docs/specs/platform/09-storage-evidence.md`
4. `docs/specs/platform/06-model-tool-access-gateway.md`
5. `docs/specs/platform/03-ai-app-contract.md`
6. `docs/specs/platform/04-document-review-assistant.md`
7. `docs/specs/platform/10-human-review-workflow.md`
8. `docs/specs/platform/11-evaluation-feedback-loop.md`
9. `docs/specs/platform/12-release-cicd-rollback.md`
10. `docs/specs/platform/13-dashboard-business-value.md`
11. `docs/specs/platform/02-intake-contract.md`
12. `docs/specs/platform/05-template-blueprints.md`
13. `docs/specs/platform/README.md`

Each file is one task. A final verification task confirms cross-cutting consistency.

---

### Task 1: `07-governance-registry.md` — Add lifecycle, mapping table, Related Specs, and update app.updated row

**Files:**
- Modify: `docs/specs/platform/07-governance-registry.md`

- [ ] **Step 1.1: Add `review_profile.created` and `review_profile.updated` to the `app.updated` canonical row**

Use Edit with `old_string`:

```
| `app.updated` | Phase 2 governed MVP | configuration_changed |
```

and `new_string`:

```
| `app.updated` | Phase 2 governed MVP | configuration_changed, review_profile.created, review_profile.updated |
```

- [ ] **Step 1.2: Verify the row was updated**

Run: `grep -n "review_profile.created, review_profile.updated" docs/specs/platform/07-governance-registry.md`
Expected: one match on the `app.updated` row.

- [ ] **Step 1.3: Insert the Governed Asset Lifecycle section**

Insert a new section between the existing "Audit Events" section and the "Lineage" section. Use Edit with `old_string`:

```
## Lineage
```

and `new_string` (the new section followed by the original `## Lineage` heading):

````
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
````

- [ ] **Step 1.4: Verify the Governed Asset Lifecycle section was inserted**

Run: `grep -n "## Governed Asset Lifecycle" docs/specs/platform/07-governance-registry.md`
Expected: one match.

Run: `grep -c "Per-Asset Application" docs/specs/platform/07-governance-registry.md`
Expected: `1`.

- [ ] **Step 1.5: Append the Domain-Action Reference Table and Related Specs at the end of the file**

The file currently ends with the last Acceptance Criteria bullet at line 248. Use Edit with `old_string`:

```
- Audit access is scoped by assignment or ownership except for platform-admin global access and audited break-glass exceptions.
```

and `new_string`:

````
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
````

- [ ] **Step 1.6: Verify the appendix and Related Specs were added**

Run: `grep -n "## Domain-Action Reference Table" docs/specs/platform/07-governance-registry.md`
Expected: one match.

Run: `grep -n "## Related Specs" docs/specs/platform/07-governance-registry.md`
Expected: one match.

Run: `grep -c "human_review.updated" docs/specs/platform/07-governance-registry.md`
Expected: at least `6` (one canonical row + five mapping rows).

- [ ] **Step 1.7 (optional, if git): Commit**

```bash
git add docs/specs/platform/07-governance-registry.md
git commit -m "docs(platform): add governed asset lifecycle, audit mapping appendix, related specs to 07"
```

---

### Task 2: `08-risk-security-access.md` — Risk Card lifecycle reference, Sensitive Data Declaration, YAML field, reduced readiness checklist

**Files:**
- Modify: `docs/specs/platform/08-risk-security-access.md`

- [ ] **Step 2.1: Rewrite Risk Card Lifecycle to reference `07`**

Use Edit with `old_string`:

```
### Risk Card Lifecycle

| Status | Meaning |
|---|---|
| Draft | The card is being created from intake, prototype review, and selected template details. |
| Ready for UAT | Required fields are complete enough for `staging_uat` validation. |
| Approved for Production | Risk level, review requirement, access policy, owners, rollback owner, and release approver are complete and approved. |
| Superseded | A newer version replaces this card. The old card remains available for lineage and audit. |
```

and `new_string`:

```
### Risk Card Lifecycle

The Risk Card follows the canonical Governed Asset Lifecycle in `07-governance-registry.md`. Risk Cards use these states: `draft`, `ready_for_uat`, `approved_for_production`, `superseded`. Risk Cards do not use `deprecated` or `retired`; an old card stays linked for lineage as `superseded`.

Risk-Card-specific transition rules:

- A Risk Card cannot move to `approved_for_production` until risk level, review requirement, access policy, owners, rollback owner, and release approver are complete and approved.
- Superseding a Risk Card creates a new version; the previous version remains queryable for audit.
```

- [ ] **Step 2.2: Verify Risk Card Lifecycle was rewritten**

Run: `grep -n "canonical Governed Asset Lifecycle" docs/specs/platform/08-risk-security-access.md`
Expected: one match.

- [ ] **Step 2.3: Add Sensitive Data Declaration subsection**

Insert a new subsection immediately before "## AI Risk Card Template". Use Edit with `old_string`:

```
## AI Risk Card Template
```

and `new_string`:

````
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
````

- [ ] **Step 2.4: Verify Sensitive Data Declaration was added**

Run: `grep -n "## Sensitive Data Declaration" docs/specs/platform/08-risk-security-access.md`
Expected: one match.

- [ ] **Step 2.5: Replace `audit_event_requirements:` in the YAML template**

Use Edit with `old_string`:

```
security:
  secret_handling_notes:
  sensitive_data_controls:
  audit_event_requirements:
  retention_notes:
```

and `new_string`:

```
security:
  secret_handling_notes:
  sensitive_data_controls:
  sensitive_data_declarations:  # see Sensitive Data Declaration section
  additional_audit_requirements:  # canonical event catalog is in 07-governance-registry.md
  retention_notes:
```

- [ ] **Step 2.6: Reduce the Production Readiness Checklist to risk-specific items**

Use Edit with `old_string`:

```
## Production Readiness Checklist

Before internal production release, the app must satisfy:

- AI Risk Card approved for production
- AI App Contract approved for production
- risk level assigned and justified
- required owners named
- SSO/RBAC configured
- required permissions mapped to user groups
- production model route approved
- production MCP tool access approved where applicable
- write-action tools disabled or explicitly approved with confirmation flow
- human review flow working where required
- named approval configured for high-risk apps
- sensitive data controls configured
- trace redaction configured where needed
- audit event emission enabled
- rollback owner and rollback path documented
- release approver recorded
```

and `new_string`:

```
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
```

- [ ] **Step 2.7: Verify the readiness section was reduced**

Run: `grep -n "Canonical home: \`12-release-cicd-rollback.md\`" docs/specs/platform/08-risk-security-access.md`
Expected: one match.

Run: `grep -c "## Production Readiness Checklist" docs/specs/platform/08-risk-security-access.md`
Expected: `0` (heading was renamed).

- [ ] **Step 2.8 (optional, if git): Commit**

```bash
git add docs/specs/platform/08-risk-security-access.md
git commit -m "docs(platform): link 08 to 07 lifecycle, add sensitive data declaration, reduce readiness checklist"
```

---

### Task 3: `09-storage-evidence.md` — Direct-write redaction paragraph and deletion out-of-scope line

**Files:**
- Modify: `docs/specs/platform/09-storage-evidence.md`

- [ ] **Step 3.1: Add the direct-write redaction paragraph and the deletion out-of-scope line at the end of the "MLflow AI Evidence Layer" section**

Use Edit with `old_string`:

```
MLflow should store links, metadata, redacted payload excerpts, evaluation metrics, and trace references. It must not become the source of truth for workflow state, review status, document access, or audit events.
```

and `new_string`:

```
MLflow should store links, metadata, redacted payload excerpts, evaluation metrics, and trace references. It must not become the source of truth for workflow state, review status, document access, or audit events.

### Direct-Write Redaction

Apps and templates that write directly to MLflow trace metadata, dashboard metrics, or evaluation exports must apply the Risk-Card-declared sensitive data declaration before writing. Direct writes are allowed but must use the same redaction utility as the gateway path; see `06-model-tool-access-gateway.md` and the Sensitive Data Declaration section in `08-risk-security-access.md`.

### Deletion And Data-Subject Rights

Deletion and data-subject-rights handling are out of scope for the MVP and are deferred to a future spec. Apps must still respect Risk-Card retention rules. The platform must not hard-code assumptions that prevent future implementation of deletion or anonymization.
```

- [ ] **Step 3.2: Verify both additions**

Run: `grep -n "### Direct-Write Redaction" docs/specs/platform/09-storage-evidence.md`
Expected: one match.

Run: `grep -n "### Deletion And Data-Subject Rights" docs/specs/platform/09-storage-evidence.md`
Expected: one match.

- [ ] **Step 3.3 (optional, if git): Commit**

```bash
git add docs/specs/platform/09-storage-evidence.md
git commit -m "docs(platform): add direct-write redaction and deletion scope note to 09"
```

---

### Task 4: `06-model-tool-access-gateway.md` — Trusted environment derivation, redaction enforcement, audit event rewrite

**Files:**
- Modify: `docs/specs/platform/06-model-tool-access-gateway.md`

- [ ] **Step 4.1: Add a Trusted Environment Derivation note**

Insert a new subsection immediately before "### Model Route Policy Checks". Use Edit with `old_string`:

```
The gateway must not trust caller-supplied actor ID, environment, risk level, or policy version as authoritative. If a request carries asserted values for observability or compatibility, the gateway must compare them with trusted values and deny or flag mismatches according to policy.

### Model Route Policy Checks
```

and `new_string`:

```
The gateway must not trust caller-supplied actor ID, environment, risk level, or policy version as authoritative. If a request carries asserted values for observability or compatibility, the gateway must compare them with trusted values and deny or flag mismatches according to policy.

### Trusted Environment Derivation

The gateway derives the trusted environment value from the deployment manifest or signed runtime configuration, not from request headers or caller-supplied fields. Implementations may use a deployment-time environment variable, a mounted configuration file, or an equivalent trusted source. If the trusted environment cannot be determined, requests must fail closed.

### Model Route Policy Checks
```

- [ ] **Step 4.2: Verify the Trusted Environment Derivation subsection was added**

Run: `grep -n "### Trusted Environment Derivation" docs/specs/platform/06-model-tool-access-gateway.md`
Expected: one match.

- [ ] **Step 4.3: Extend the secret-scanning subsection with redaction enforcement**

Use Edit with `old_string`:

```
Secret scanning and redaction must run before provider calls, tool calls, audit persistence, MLflow tracing, dashboard metrics, and application logs. High-confidence secrets should deny the request; lower-confidence matches may be redacted with deterministic markers when policy allows.
```

and `new_string`:

```
Secret scanning and redaction must run before provider calls, tool calls, audit persistence, MLflow tracing, dashboard metrics, and application logs. High-confidence secrets should deny the request; lower-confidence matches may be redacted with deterministic markers when policy allows.

The gateway also enforces Risk-Card-declared sensitive data declaration on inbound payloads, outbound model/tool inputs, audit metadata, and any MLflow trace metadata it observes. The Risk Card is the single source of truth for what is sensitive; see `08-risk-security-access.md`. Apps that write directly to MLflow or dashboard metrics must apply the same declaration before writing (see `09-storage-evidence.md`).
```

- [ ] **Step 4.4: Verify the redaction enforcement extension**

Run: `grep -n "Risk-Card-declared sensitive data declaration" docs/specs/platform/06-model-tool-access-gateway.md`
Expected: one match.

- [ ] **Step 4.5: Rewrite the Required Audit Events list with canonical mapping**

Use Edit with `old_string`:

```
The gateway must emit audit events for:

- `model.called`
- `mcp_tool.called`
- `policy.denied`
- `policy.requires_human_confirmation`
- `write_action.proposed`
- `write_action.confirmed`
- `write_action.rejected`
- `write_action.executed`

Event names should stay aligned with the broader audit event catalog in `07-governance-registry.md`. If the MVP keeps a smaller event taxonomy, the gateway-specific events may be represented as `metadata.action` under the nearest canonical audit event type.
```

and `new_string`:

```
The gateway must emit audit events for each item below. Each item is shown with its canonical event type and `metadata.action` value; the full mapping lives in the Domain-Action Reference Table in `07-governance-registry.md`.

| Domain name | Canonical event type | `metadata.action` |
|---|---|---|
| `model.called` | `model.called` | `called` (or `failed`) |
| `mcp_tool.called` | `mcp_tool.called` | `called` (or `denied`, `failed`) |
| `policy.denied` | `policy.updated` | `denied` |
| `policy.requires_human_confirmation` | `policy.updated` | `requires_human_confirmation` |
| `write_action.proposed` | `write_action.updated` | `proposed` |
| `write_action.confirmed` | `write_action.updated` | `confirmed` |
| `write_action.rejected` | `write_action.updated` | `rejected` |
| `write_action.executed` | `write_action.updated` | `executed` |
```

- [ ] **Step 4.6: Verify the audit event list was rewritten**

Run: `grep -c "Canonical event type" docs/specs/platform/06-model-tool-access-gateway.md`
Expected: at least `1`.

Run: `grep -c "policy.requires_human_confirmation" docs/specs/platform/06-model-tool-access-gateway.md`
Expected: at least `1` (now appears in the mapping table).

- [ ] **Step 4.7 (optional, if git): Commit**

```bash
git add docs/specs/platform/06-model-tool-access-gateway.md
git commit -m "docs(platform): add trusted env derivation, redaction enforcement, canonical audit mapping to 06"
```

---

### Task 5: `03-ai-app-contract.md` — Contract Status lifecycle reference, dedup SOT lines, YAML risk_reviewer, prompt lifecycle

**Files:**
- Modify: `docs/specs/platform/03-ai-app-contract.md`

- [ ] **Step 5.1: Rewrite Contract Status to reference the canonical lifecycle**

Use Edit with `old_string`:

```
### Contract Status

| Status | Meaning |
|---|---|
| Draft | Contract is being written from the Prototype Spec and selected template. |
| Ready for UAT | Required fields are complete enough for `staging_uat` validation. |
| Approved for Production | Owners, reviewers, evaluation gates, access policies, and release approval are complete. |
| Deprecated | App is still visible for lineage, audit, or rollback, but is no longer the active production contract. |
| Retired | App is no longer available for normal use. Records remain for retention and audit. |

Allowed normal transitions are `Draft -> Ready for UAT -> Approved for Production -> Deprecated -> Retired`. Emergency rollback may restore a previous `Approved for Production` contract only through the release and rollback process in `12-release-cicd-rollback.md`.
```

and `new_string`:

```
### Contract Status

The AI App Contract follows the canonical Governed Asset Lifecycle in `07-governance-registry.md`. AI App Contracts use these states: `draft`, `ready_for_uat`, `approved_for_production`, `deprecated`, `retired`. They do not use `superseded`; a superseding contract creates a new version of the same governed asset.

Contract-specific transition rules:

- A contract cannot move to `approved_for_production` until owners, reviewers, evaluation gates, access policies, and release approval are complete.
- Emergency rollback may restore a previously `approved_for_production` contract only through the release and rollback process in `12-release-cicd-rollback.md`.
```

- [ ] **Step 5.2: Verify Contract Status was rewritten**

Run: `grep -n "canonical Governed Asset Lifecycle" docs/specs/platform/03-ai-app-contract.md`
Expected: one match.

- [ ] **Step 5.3: Remove duplicate source-of-truth lines from Section 7 (Evidence)**

Use Edit with `old_string`:

```
Required fields:

- evidence requirement
- source display pattern
- document chunk ID requirement where applicable
- source retrieval audit event requirement
- evidence storage location
- source of truth for processing state, review status, and evaluation marker

Apps that use documents, policies, or knowledge sources must show supporting evidence to reviewers and preserve evidence links in workflow records.
```

and `new_string`:

```
Required fields:

- evidence requirement
- source display pattern
- document chunk ID requirement where applicable
- source retrieval audit event requirement
- evidence storage location

Apps that use documents, policies, or knowledge sources must show supporting evidence to reviewers and preserve evidence links in workflow records.

Source-of-truth declarations for processing state, review status, and evaluation marker live in Section 11 (Storage And Evidence Boundary).
```

- [ ] **Step 5.4: Verify the SOT lines were moved**

Run: `grep -c "source of truth for processing state, review status, and evaluation marker" docs/specs/platform/03-ai-app-contract.md`
Expected: `0` (the original phrasing should no longer appear in Section 7).

Run: `grep -n "Source-of-truth declarations" docs/specs/platform/03-ai-app-contract.md`
Expected: one match in Section 7 pointing at Section 11.

- [ ] **Step 5.5: Add prompt-version lifecycle reference to the Prompt Version subsection**

Use Edit with `old_string`:

```
Prompt versions must be governed assets. Production apps must use an approved prompt version, not prompt text copied from an unmanaged Claude chat history.

Prompt version changes must generate audit events and must be compatible with the app output schema.
```

and `new_string`:

```
Prompt versions must be governed assets. Production apps must use an approved prompt version, not prompt text copied from an unmanaged Claude chat history.

Prompt versions follow the canonical Governed Asset Lifecycle in `07-governance-registry.md`. Prompt versions use these states: `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired`.

Prompt version changes must generate audit events and must be compatible with the app output schema.
```

- [ ] **Step 5.6: Verify the prompt-version lifecycle reference**

Run: `grep -n "Prompt versions follow the canonical Governed Asset Lifecycle" docs/specs/platform/03-ai-app-contract.md`
Expected: one match.

- [ ] **Step 5.7: Fix YAML `risk_reviewer` placement — keep only under `owners`**

Inspect the YAML template at `app_identity:` and `owners:`. The `app_identity` block currently has no explicit `risk_reviewer` key; the duplication is in the surrounding prose. Verify by reading the section. If the template has only one `risk_reviewer` line (under `owners`), this step is a no-op — confirm and continue. If `risk_reviewer` appears in both blocks, use Edit to remove the duplicate from `app_identity` and keep only the `owners.risk_reviewer` line.

Run: `grep -nc "  risk_reviewer:" docs/specs/platform/03-ai-app-contract.md`
Expected: `1` (one occurrence). If `2`, find the second occurrence and remove the one inside `app_identity:`.

- [ ] **Step 5.8 (optional, if git): Commit**

```bash
git add docs/specs/platform/03-ai-app-contract.md
git commit -m "docs(platform): link contract status to 07 lifecycle, dedup SOT lines, add prompt lifecycle ref"
```

---

### Task 6: `04-document-review-assistant.md` — JSON placeholders, evidence note, audit list rewrite, profile lifecycle reference

**Files:**
- Modify: `docs/specs/platform/04-document-review-assistant.md`

- [ ] **Step 6.1: Replace JSON placeholder strings with angle-bracket markers**

Use Edit with `replace_all=true` on each of the placeholder-style fields. Open the file and locate the structured output schema block. The current example contains lines like:

```
  "output_id": "output_id",
  "workflow_run_id": "workflow_run_id",
  "trace_id": "trace_id",
  "model_call_id": "model_call_id",
```

Use Edit (one call per replacement, with `replace_all=true`) for each of:

- `"output_id": "output_id"` → `"output_id": "<output_id>"`
- `"workflow_run_id": "workflow_run_id"` → `"workflow_run_id": "<workflow_run_id>"`
- `"trace_id": "trace_id"` → `"trace_id": "<trace_id>"`
- `"model_call_id": "model_call_id"` → `"model_call_id": "<model_call_id>"`
- `"field_id": "profile_field_id"` → `"field_id": "<profile_field_id>"`
- `"finding_id": "finding_id"` → `"finding_id": "<finding_id>"`
- `"category_id": "profile_category_id"` → `"category_id": "<profile_category_id>"`
- `"item_id": "profile_item_id"` → `"item_id": "<profile_item_id>"`
- `"risk_flag_id": "risk_flag_id"` → `"risk_flag_id": "<risk_flag_id>"`
- `"risk_rule_id": "profile_risk_rule_id"` → `"risk_rule_id": "<profile_risk_rule_id>"`
- `"recommendation_id": "recommendation_id"` → `"recommendation_id": "<recommendation_id>"`
- `["chunk_id"]` → `["<chunk_id>"]`

- [ ] **Step 6.2: Verify placeholders were replaced**

Run: `grep -c '"workflow_run_id": "workflow_run_id"' docs/specs/platform/04-document-review-assistant.md`
Expected: `0`.

Run: `grep -c '"workflow_run_id": "<workflow_run_id>"' docs/specs/platform/04-document-review-assistant.md`
Expected: at least `1`.

Run: `grep -c '\["chunk_id"\]' docs/specs/platform/04-document-review-assistant.md`
Expected: `0`.

- [ ] **Step 6.3: Add a clarifying note on top-level vs per-section evidence/confidence**

Use Edit with `old_string`:

```
Evidence must be attached at the smallest useful level. The app must not rely only on a global evidence list when a specific field, finding, risk flag, or recommendation depends on document content.
```

and `new_string`:

```
Evidence must be attached at the smallest useful level. The app must not rely only on a global evidence list when a specific field, finding, risk flag, or recommendation depends on document content.

Top-level `evidence_chunk_ids` and `confidence` are workflow-level summaries; per-section evidence and confidence are authoritative for that section. When a reviewer or downstream consumer must decide based on a specific field, finding, risk flag, or recommendation, they should use the per-section values, not the top-level summary.
```

- [ ] **Step 6.4: Verify the note was added**

Run: `grep -n "Top-level \`evidence_chunk_ids\` and \`confidence\` are workflow-level summaries" docs/specs/platform/04-document-review-assistant.md`
Expected: one match.

- [ ] **Step 6.5: Add a Review Profile lifecycle reference**

Use Edit with `old_string`:

```
Profile config changes are release-relevant and must be auditable.
```

and `new_string`:

```
Profile config changes are release-relevant and must be auditable.

Review profile versions follow the canonical Governed Asset Lifecycle in `07-governance-registry.md`. Review profile versions use these states: `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired`.
```

- [ ] **Step 6.6: Verify the profile lifecycle reference**

Run: `grep -n "Review profile versions follow the canonical Governed Asset Lifecycle" docs/specs/platform/04-document-review-assistant.md`
Expected: one match.

- [ ] **Step 6.7: Rewrite the Required app-specific audit events list with canonical mapping**

Use Edit with `old_string`:

```
Required app-specific audit events:

- `document.uploaded`
- `document.upload_validation_failed`
- `document.text_extraction_completed`
- `document.text_extraction_failed`
- `document.chunking_completed`
- `document.chunking_failed`
- `output.generated`
- `output.generation_failed`
- `output.validation_failed`
- `document.retrieved`
- `human_review.approved`
- `human_review.rejected`
- `human_review.correction_requested`
- `human_review.corrected`
- `human_review.commented`
- `evaluation.example_marked`
- `review_profile.created`
- `review_profile.updated`
- `prompt.version_changed`
- `app.configuration_changed`

The canonical audit event schema and required platform event names live in `07-governance-registry.md`.

App-specific event names should be stored using the nearest canonical event type from `07-governance-registry.md`, with the app-specific action preserved in `metadata.action`.
```

and `new_string`:

```
Required app-specific audit events. Each row shows the domain name used in this spec, the canonical event type to store under, and the `metadata.action` value. The full mapping lives in the Domain-Action Reference Table in `07-governance-registry.md`.

| Domain name | Canonical event type | `metadata.action` |
|---|---|---|
| `document.uploaded` | `document.updated` | `uploaded` |
| `document.upload_validation_failed` | `document.updated` | `upload_validation_failed` |
| `document.text_extraction_completed` | `document.updated` | `text_extraction_completed` |
| `document.text_extraction_failed` | `document.updated` | `text_extraction_failed` |
| `document.chunking_completed` | `document.updated` | `chunking_completed` |
| `document.chunking_failed` | `document.updated` | `chunking_failed` |
| `output.generated` | `output.generated` | `generated` |
| `output.generation_failed` | `output.generated` | `generation_failed` |
| `output.validation_failed` | `output.generated` | `validation_failed` |
| `document.retrieved` | `document.retrieved` | `chunk_retrieved` or `source_retrieved` |
| `human_review.approved` | `human_review.updated` | `approved` |
| `human_review.rejected` | `human_review.updated` | `rejected` |
| `human_review.correction_requested` | `human_review.updated` | `correction_requested` |
| `human_review.corrected` | `human_review.updated` | `corrected` |
| `human_review.commented` | `human_review.updated` | `commented` |
| `evaluation.example_marked` | `evaluation.example_marked` | `marked`, `rejected_as_candidate`, `promoted_to_dataset` |
| `review_profile.created` | `app.updated` | `review_profile.created` |
| `review_profile.updated` | `app.updated` | `review_profile.updated` |
| `prompt.version_changed` | `prompt.version_changed` | `created`, `approved`, `changed` |
| `app.configuration_changed` | `app.updated` | `configuration_changed` |
```

- [ ] **Step 6.8: Verify the rewritten audit event list**

Run: `grep -c "Canonical event type" docs/specs/platform/04-document-review-assistant.md`
Expected: at least `1`.

Run: `grep -c '- \`document.uploaded\`$' docs/specs/platform/04-document-review-assistant.md`
Expected: `0` (old bullet form should be gone).

- [ ] **Step 6.9 (optional, if git): Commit**

```bash
git add docs/specs/platform/04-document-review-assistant.md
git commit -m "docs(platform): clean JSON placeholders, evidence note, audit mapping, profile lifecycle ref in 04"
```

---

### Task 7: `10-human-review-workflow.md` — Rewrite audit event list with canonical mapping

**Files:**
- Modify: `docs/specs/platform/10-human-review-workflow.md`

- [ ] **Step 7.1: Rewrite the Required human review audit events list**

Use Edit with `old_string`:

```
Required human review audit events:

- `human_review.approved`
- `human_review.rejected`
- `human_review.correction_requested`
- `human_review.corrected`
- `human_review.commented`
- `evaluation.example_marked`
- `write_action.confirmation_required`
- `write_action.confirmed`
- `write_action.rejected`
- `write_action.expired`
- `write_action.executed`
- `write_action.execution_failed`

Audit events must include workflow run ID, actor ID, environment, asset namespace, action, outcome, risk level where applicable, and trace ID where available.

Implementations should store these using the canonical event types in `07-governance-registry.md`, preserving the specific review or write-action value in `metadata.action`.
```

and `new_string`:

```
Required human review audit events. Each row shows the domain name used in this spec, the canonical event type to store under, and the `metadata.action` value. The full mapping lives in the Domain-Action Reference Table in `07-governance-registry.md`.

| Domain name | Canonical event type | `metadata.action` |
|---|---|---|
| `human_review.approved` | `human_review.updated` | `approved` |
| `human_review.rejected` | `human_review.updated` | `rejected` |
| `human_review.correction_requested` | `human_review.updated` | `correction_requested` |
| `human_review.corrected` | `human_review.updated` | `corrected` |
| `human_review.commented` | `human_review.updated` | `commented` |
| `evaluation.example_marked` | `evaluation.example_marked` | `marked`, `rejected_as_candidate`, `promoted_to_dataset` |
| `write_action.confirmation_required` | `write_action.updated` | `confirmation_required` |
| `write_action.confirmed` | `write_action.updated` | `confirmed` |
| `write_action.rejected` | `write_action.updated` | `rejected` |
| `write_action.expired` | `write_action.updated` | `expired` |
| `write_action.executed` | `write_action.updated` | `executed` |
| `write_action.execution_failed` | `write_action.updated` | `execution_failed` |

Audit events must include workflow run ID, actor ID, environment, asset namespace, action, outcome, risk level where applicable, and trace ID where available.
```

- [ ] **Step 7.2: Verify the rewritten list**

Run: `grep -c "Canonical event type" docs/specs/platform/10-human-review-workflow.md`
Expected: at least `1`.

Run: `grep -c '- \`write_action.confirmation_required\`$' docs/specs/platform/10-human-review-workflow.md`
Expected: `0`.

- [ ] **Step 7.3 (optional, if git): Commit**

```bash
git add docs/specs/platform/10-human-review-workflow.md
git commit -m "docs(platform): rewrite 10 audit events with canonical mapping"
```

---

### Task 8: `11-evaluation-feedback-loop.md` — Split soft gates and add dataset floor note

**Files:**
- Modify: `docs/specs/platform/11-evaluation-feedback-loop.md`

- [ ] **Step 8.1: Split the soft gates list into evaluation-pack and production-monitoring sub-groups**

Use Edit with `old_string`:

```
Soft gates:

- hallucination/factuality check result
- approval rate
- correction rate
- token/cost estimate
- reviewer feedback trends

Soft gates must have warning thresholds in the app evaluation pack. Warnings require technical-owner review before `staging_uat` and release-approver review before production. High-risk apps require risk-reviewer signoff when factuality, evidence coverage, approval rate, or correction rate warning thresholds are exceeded.
```

and `new_string`:

```
Soft gates split by source:

**Evaluation-pack soft gates** (sourced from evaluation runs):

- hallucination/factuality check result
- token/cost estimate

**Production-monitoring soft gates** (sourced from Supabase production review records and dashboard metrics defined in `13-dashboard-business-value.md`):

- approval rate
- correction rate
- reviewer feedback trends

Soft gates must have warning thresholds in the app evaluation pack (for evaluation-pack soft gates) or in the app contract (for production-monitoring soft gates). Warnings require technical-owner review before `staging_uat` and release-approver review before production. High-risk apps require risk-reviewer signoff when factuality, evidence coverage, approval rate, or correction rate warning thresholds are exceeded.
```

- [ ] **Step 8.2: Verify the split**

Run: `grep -n "Evaluation-pack soft gates" docs/specs/platform/11-evaluation-feedback-loop.md`
Expected: one match.

Run: `grep -n "Production-monitoring soft gates" docs/specs/platform/11-evaluation-feedback-loop.md`
Expected: one match.

- [ ] **Step 8.3: Add the dataset floor note**

Use Edit with `old_string`:

```
Each hardened app should start with a small evaluation dataset. Phase 2 governed MVP requires at least 20 test cases for a runnable or hardened app. Production gate evaluation should use 20-50 representative cases unless the release approver and risk reviewer approve a smaller dataset for a low-risk app.
```

and `new_string`:

```
Each hardened app should start with a small evaluation dataset. Phase 2 governed MVP requires at least 20 test cases for a runnable or hardened app. Production gate evaluation should use 20-50 representative cases unless the release approver and risk reviewer approve a smaller dataset for a low-risk app.

The 20-case minimum is a floor; apps should grow the dataset as they accumulate reviewed examples through the feedback loop.
```

- [ ] **Step 8.4: Verify the dataset floor note**

Run: `grep -n "The 20-case minimum is a floor" docs/specs/platform/11-evaluation-feedback-loop.md`
Expected: one match.

- [ ] **Step 8.5 (optional, if git): Commit**

```bash
git add docs/specs/platform/11-evaluation-feedback-loop.md
git commit -m "docs(platform): split soft gates and clarify dataset floor in 11"
```

---

### Task 9: `12-release-cicd-rollback.md` — Absorb readiness checklist, drop hard-gate list, add immutability and secret-scanning gate

**Files:**
- Modify: `docs/specs/platform/12-release-cicd-rollback.md`

- [ ] **Step 9.1: Add secret-scanning CI gate to the CI/CD Requirements list**

Use Edit with `old_string`:

```
GitHub Actions should:

- build Docker images
- run unit tests
- run integration checks
- run basic AI evaluation checks
- deploy to dev
- promote to `staging_uat`
- promote to internal production after approval
- support rollback
```

and `new_string`:

```
GitHub Actions should:

- build Docker images
- run unit tests
- run integration checks
- run basic AI evaluation checks
- run secret scanning on every build (high-confidence secret matches block the build; canonical secret policy lives in `08-risk-security-access.md`)
- deploy to dev
- promote to `staging_uat`
- promote to internal production after approval
- support rollback
```

- [ ] **Step 9.2: Verify the secret-scanning CI gate**

Run: `grep -n "run secret scanning on every build" docs/specs/platform/12-release-cicd-rollback.md`
Expected: one match.

- [ ] **Step 9.3: Drop the restated hard-gate list and point to `11`**

Use Edit with `old_string`:

```
Production promotion combines automated gates and manual approval.

Hard automated gates:

- unit tests pass
- integration checks pass
- structured output schema validation passes
- required evidence chunk IDs are present where applicable
- basic latency threshold passes
- audit event emission is enabled

Manual approval gates:

- business owner approval
- technical owner approval
- rollback owner acknowledgement
- release approver approval from the AI Risk Card
- risk reviewer approval for high-risk apps
```

and `new_string`:

```
Production promotion combines automated gates and manual approval.

**Hard automated gates.** Canonical definitions live in the Evaluation Gate Policy table in `11-evaluation-feedback-loop.md`. Release promotion verifies the hard gates from the release-linked evaluation run. CI must also run unit tests, integration checks, and the secret-scanning gate listed in CI/CD Requirements above.

**Manual approval gates:**

- business owner approval
- technical owner approval
- rollback owner acknowledgement
- release approver approval from the AI Risk Card
- risk reviewer approval for high-risk apps
```

- [ ] **Step 9.4: Verify the hard-gate list was replaced with a pointer**

Run: `grep -n "Canonical definitions live in the Evaluation Gate Policy table" docs/specs/platform/12-release-cicd-rollback.md`
Expected: one match.

Run: `grep -c "structured output schema validation passes" docs/specs/platform/12-release-cicd-rollback.md`
Expected: `0` (specific gate list no longer restated here).

- [ ] **Step 9.5: Add the production readiness checklist (absorbed from `08`) and release-record immutability**

Use Edit with `old_string`:

```
### Production Release Evidence

The production release record must include:

- release version
- approved AI App Contract version
- approved production AI Risk Card version
- container image reference
- prompt version
- model route version
- tool-access policy version where applicable
- effective policy version
- evaluation run ID and hard-gate result
- audit event coverage check
- SSO/RBAC check
- rollback manifest and last-tested timestamp
- release approver and owner approvals
```

and `new_string`:

```
### Production Release Evidence

The production release record must include:

- release version
- approved AI App Contract version
- approved production AI Risk Card version
- container image reference
- prompt version
- model route version
- tool-access policy version where applicable
- effective policy version
- evaluation run ID and hard-gate result
- audit event coverage check
- SSO/RBAC check
- rollback manifest and last-tested timestamp
- release approver and owner approvals

Approved release records are immutable. Changes after approval require a new release record. Rollback restores a previous release record; it does not modify an existing one.

### Production Readiness Checklist

This is the canonical production readiness checklist. Risk-specific items are summarized in `08-risk-security-access.md` and link back here.

Before internal production release, the app must satisfy:

- AI App Contract approved for production
- AI Risk Card approved for production
- risk level assigned and justified
- business owner assigned
- technical owner assigned
- rollback owner assigned
- release approver recorded
- required owners named
- template selected
- model access approved
- MCP tool access approved where applicable
- production prompt version approved
- production policy version approved
- SSO/RBAC configured
- required permissions mapped to user groups
- write-action tools disabled or explicitly approved with confirmation flow
- human review flow working where required
- named approval configured for high-risk apps
- sensitive data declarations configured (see `08-risk-security-access.md`)
- trace redaction configured where needed
- audit event emission enabled
- secret scanning passes in CI
- hard evaluation gates pass on the release dataset version
- rollback owner and rollback path documented
- rollback rehearsal evidence recorded
```

- [ ] **Step 9.6: Verify the readiness checklist and immutability statement**

Run: `grep -n "Approved release records are immutable" docs/specs/platform/12-release-cicd-rollback.md`
Expected: one match.

Run: `grep -n "### Production Readiness Checklist" docs/specs/platform/12-release-cicd-rollback.md`
Expected: one match.

- [ ] **Step 9.7 (optional, if git): Commit**

```bash
git add docs/specs/platform/12-release-cicd-rollback.md
git commit -m "docs(platform): absorb readiness checklist, drop hard-gate restatement, add immutability and secret-scan gate to 12"
```

---

### Task 10: `13-dashboard-business-value.md` — Baseline-per-profile clarification and audit-coverage formula

**Files:**
- Modify: `docs/specs/platform/13-dashboard-business-value.md`

- [ ] **Step 10.1: Clarify baseline granularity in the time-saved formula**

Use Edit with `old_string`:

```
The business owner sets the baseline manual minutes for each app. The formula is aggregate over the selected dashboard time window; it is not a per-run value unless the dashboard explicitly labels it as per-run.
```

and `new_string`:

```
Baseline manual minutes are configured per app, optionally per profile when the app has multiple workflow variants (for example, the three Document Review profiles defined in `04-document-review-assistant.md`). The dashboard uses the most specific baseline available: per-profile if configured, otherwise per-app. The formula is aggregate over the selected dashboard time window; it is not a per-run value unless the dashboard explicitly labels it as per-run.
```

- [ ] **Step 10.2: Verify the baseline clarification**

Run: `grep -n "Baseline manual minutes are configured per app, optionally per profile" docs/specs/platform/13-dashboard-business-value.md`
Expected: one match.

- [ ] **Step 10.3: Define audit coverage as a numeric ratio**

Use Edit with `old_string`:

```
| Audit coverage | Required audit events emitted for release-critical actions. | Supabase audit events | Platform admin | Release window | Per release |
```

and `new_string`:

```
| Audit coverage | Required audit events emitted for release-critical actions, divided by required audit events expected for the same actions. Value in [0.0, 1.0]; production requires 1.0. | Supabase audit events | Platform admin | Release window | Per release |
```

- [ ] **Step 10.4: Verify the audit-coverage formula**

Run: `grep -n "Value in \[0.0, 1.0\]; production requires 1.0" docs/specs/platform/13-dashboard-business-value.md`
Expected: one match.

- [ ] **Step 10.5 (optional, if git): Commit**

```bash
git add docs/specs/platform/13-dashboard-business-value.md
git commit -m "docs(platform): clarify baseline granularity and audit-coverage formula in 13"
```

---

### Task 11: `02-intake-contract.md` — Vocabulary fix and lifecycle cross-link

**Files:**
- Modify: `docs/specs/platform/02-intake-contract.md`

- [ ] **Step 11.1: Fix the `runnable_template` vocabulary**

Use Edit with `old_string`:

```
- Template maturity is recorded and matches the target phase. For MVP production, only runnable or hardened templates can proceed beyond `staging_uat`.
```

and `new_string`:

```
- Template maturity is recorded and matches the target phase. For MVP production, only `runnable_template` maturity can proceed beyond `staging_uat`; `starter_blueprint` and `future_template` cannot.
```

- [ ] **Step 11.2: Verify the vocabulary fix**

Run: `grep -c "runnable or hardened templates" docs/specs/platform/02-intake-contract.md`
Expected: `0`.

Run: `grep -n 'only \`runnable_template\` maturity can proceed beyond' docs/specs/platform/02-intake-contract.md`
Expected: one match.

- [ ] **Step 11.3: Add a cross-link to the canonical lifecycle**

Use Edit with `old_string`:

```
## Intake Workflow

The MVP uses these intake statuses:
```

and `new_string`:

```
## Intake Workflow

Intake records use a status model specific to intake; they do not follow the Governed Asset Lifecycle in `07-governance-registry.md` because they are workflow-process records, not governed assets that promote across environments. Use the statuses below.

The MVP uses these intake statuses:
```

- [ ] **Step 11.4: Verify the lifecycle cross-link**

Run: `grep -n "they do not follow the Governed Asset Lifecycle" docs/specs/platform/02-intake-contract.md`
Expected: one match.

- [ ] **Step 11.5 (optional, if git): Commit**

```bash
git add docs/specs/platform/02-intake-contract.md
git commit -m "docs(platform): fix template-maturity vocabulary and add lifecycle cross-link in 02"
```

---

### Task 12: `05-template-blueprints.md` — Blueprint acceptance scope sentence

**Files:**
- Modify: `docs/specs/platform/05-template-blueprints.md`

- [ ] **Step 12.1: Add the scope sentence to Blueprint Boundary**

Use Edit with `old_string`:

```
## Blueprint Boundary

These blueprints should not be treated as fully runnable production apps in the MVP. When hardened later, they must conform to `03-ai-app-contract.md` and the same governance, review, evaluation, and release requirements as other internal apps.
```

and `new_string`:

```
## Blueprint Boundary

These blueprints should not be treated as fully runnable production apps in the MVP. When hardened later, they must conform to `03-ai-app-contract.md` and the same governance, review, evaluation, and release requirements as other internal apps.

Starter blueprints are not required to satisfy `04-document-review-assistant.md` acceptance criteria; that gate applies only to the runnable Document Review Assistant. Blueprint acceptance is satisfied by the artifacts listed in this spec.
```

- [ ] **Step 12.2: Verify the scope sentence**

Run: `grep -n "Blueprint acceptance is satisfied by the artifacts listed in this spec" docs/specs/platform/05-template-blueprints.md`
Expected: one match.

- [ ] **Step 12.3 (optional, if git): Commit**

```bash
git add docs/specs/platform/05-template-blueprints.md
git commit -m "docs(platform): clarify blueprint acceptance scope in 05"
```

---

### Task 13: `README.md` — Update Canonical Requirement Rule examples

**Files:**
- Modify: `docs/specs/platform/README.md`

- [ ] **Step 13.1: Extend the Canonical Requirement Rule example list**

Use Edit with `old_string`:

```
Examples:

- Risk-level definitions live in `08-risk-security-access.md`.
- Audit event schema and required audit event types live in `07-governance-registry.md`.
- Supabase and MLflow boundaries live in `09-storage-evidence.md`.
- Release gates and rollback requirements live in `12-release-cicd-rollback.md`.
- Document Review output schema and 50 MB upload limit live in `04-document-review-assistant.md`.
```

and `new_string`:

```
Examples:

- Risk-level definitions live in `08-risk-security-access.md`.
- Audit event schema and required audit event types live in `07-governance-registry.md`.
- Domain-Action Reference Table (audit event mapping) lives in `07-governance-registry.md`.
- Governed Asset Lifecycle lives in `07-governance-registry.md`.
- Sensitive Data Declaration lives in `08-risk-security-access.md`.
- Supabase and MLflow boundaries live in `09-storage-evidence.md`.
- Release gates and rollback requirements live in `12-release-cicd-rollback.md`.
- Production readiness checklist lives in `12-release-cicd-rollback.md`.
- Document Review output schema and 50 MB upload limit live in `04-document-review-assistant.md`.
```

- [ ] **Step 13.2: Verify the additions**

Run: `grep -n "Domain-Action Reference Table" docs/specs/platform/README.md`
Expected: one match.

Run: `grep -n "Governed Asset Lifecycle lives in" docs/specs/platform/README.md`
Expected: one match.

Run: `grep -n "Production readiness checklist lives in" docs/specs/platform/README.md`
Expected: one match.

- [ ] **Step 13.3 (optional, if git): Commit**

```bash
git add docs/specs/platform/README.md
git commit -m "docs(platform): add new canonical homes to README example list"
```

---

### Task 14: Final cross-cutting verification pass

**Files:**
- Read-only: all files in `docs/specs/platform/`

This task runs the §5 acceptance criteria from the design doc as `grep` checks. Each check should pass; if any fails, return to the relevant task and fix.

- [ ] **Step 14.1: Verify every domain-action name in `04`, `06`, `10` appears in the `07` mapping table**

Run:

```bash
for name in \
  document.uploaded document.upload_validation_failed \
  document.text_extraction_completed document.text_extraction_failed \
  document.chunking_completed document.chunking_failed \
  output.generated output.generation_failed output.validation_failed \
  human_review.approved human_review.rejected \
  human_review.correction_requested human_review.corrected human_review.commented \
  evaluation.example_marked review_profile.created review_profile.updated \
  prompt.version_changed app.configuration_changed \
  model.called mcp_tool.called policy.denied policy.requires_human_confirmation \
  write_action.proposed write_action.confirmation_required write_action.confirmed \
  write_action.rejected write_action.expired write_action.executed write_action.execution_failed; do
    grep -q "$name" docs/specs/platform/07-governance-registry.md || echo "MISSING in 07: $name"
done
```

Expected: no output (no "MISSING" lines).

- [ ] **Step 14.2: Verify lifecycle references are present where required**

Run: `grep -l "canonical Governed Asset Lifecycle in \`07-governance-registry.md\`" docs/specs/platform/0*.md`
Expected: at least these files listed — `03-ai-app-contract.md`, `04-document-review-assistant.md`, `08-risk-security-access.md`.

- [ ] **Step 14.3: Verify production readiness checklist exists only in `12`**

Run: `grep -l "Production Readiness Checklist" docs/specs/platform/*.md`
Expected: only `docs/specs/platform/12-release-cicd-rollback.md`. (Note: `08` was renamed to "Risk-Specific Readiness Items" in Task 2, so it should not match.)

- [ ] **Step 14.4: Verify hard-gate definitions exist only in `11`**

Run: `grep -l "Evaluation Gate Policy" docs/specs/platform/*.md`
Expected: includes `docs/specs/platform/11-evaluation-feedback-loop.md`. `12` should reference but not contain the table.

Run: `grep -c "structured output schema validation passes" docs/specs/platform/12-release-cicd-rollback.md`
Expected: `0`.

- [ ] **Step 14.5: Verify Sensitive Data Declaration is in `08` and referenced from `06` and `09`**

Run: `grep -l "Sensitive Data Declaration" docs/specs/platform/*.md`
Expected: at least `08-risk-security-access.md`.

Run: `grep -l "Risk-Card-declared sensitive data declaration\|sensitive data declaration" docs/specs/platform/06-model-tool-access-gateway.md docs/specs/platform/09-storage-evidence.md`
Expected: both files match.

- [ ] **Step 14.6: Verify `07` has a Related Specs section**

Run: `grep -c "^## Related Specs$" docs/specs/platform/07-governance-registry.md`
Expected: `1`.

- [ ] **Step 14.7: Verify `04` has no value-equals-name JSON placeholders**

Run: `grep -E '"([a-z_]+)": "\1"' docs/specs/platform/04-document-review-assistant.md`
Expected: no output.

- [ ] **Step 14.8: Verify `12` has the immutability statement and secret-scanning CI gate**

Run: `grep -n "Approved release records are immutable" docs/specs/platform/12-release-cicd-rollback.md`
Expected: one match.

Run: `grep -n "run secret scanning on every build" docs/specs/platform/12-release-cicd-rollback.md`
Expected: one match.

- [ ] **Step 14.9: Verify `11` soft gates are split**

Run: `grep -n "Evaluation-pack soft gates" docs/specs/platform/11-evaluation-feedback-loop.md`
Expected: one match.

Run: `grep -n "Production-monitoring soft gates" docs/specs/platform/11-evaluation-feedback-loop.md`
Expected: one match.

- [ ] **Step 14.10: Verify `13` has baseline granularity and audit-coverage formula**

Run: `grep -n "optionally per profile" docs/specs/platform/13-dashboard-business-value.md`
Expected: one match.

Run: `grep -n "Value in \[0.0, 1.0\]" docs/specs/platform/13-dashboard-business-value.md`
Expected: one match.

- [ ] **Step 14.11: Verify README references all new canonical homes**

Run:

```bash
for needle in "Domain-Action Reference Table" "Governed Asset Lifecycle lives in" "Sensitive Data Declaration lives in" "Production readiness checklist lives in"; do
  grep -q "$needle" docs/specs/platform/README.md || echo "MISSING in README: $needle"
done
```

Expected: no output.

- [ ] **Step 14.12: Spot-check that no spec's scope, phase model, or non-goals were altered**

Run: `grep -n "Non-Goals\|## Non-Goals" docs/specs/platform/00-platform-charter.md docs/specs/platform/04-document-review-assistant.md docs/specs/platform/10-human-review-workflow.md`
Expected: Non-Goals sections still exist where they did before. Inspect the diffs (`git diff` if git, or rely on Edit-tool history) to confirm none of the bullet content was changed by mistake.

- [ ] **Step 14.13 (optional, if git): Final commit and summary**

If using git:

```bash
git log --oneline | head -20
```

Expected: see the per-task commits in order.

Report back: "All 14 tasks complete. Cross-cutting acceptance criteria from the design doc §5 verified."
