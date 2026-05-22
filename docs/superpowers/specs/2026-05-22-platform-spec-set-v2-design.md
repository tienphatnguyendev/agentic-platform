# Platform Spec Set v2 — Edit Design

**Date:** 2026-05-22
**Scope:** Targeted edits to `docs/specs/platform/00-14*.md` and `README.md` to resolve the 10 issues surfaced in the spec set review.
**Goal:** Improve internal consistency, lock down canonical homes, and close small gaps without changing the platform's scope, phase model, or MVP non-goals.

---

## 1. Background

The platform spec set under `docs/specs/platform/` is structured as a modular split with a "canonical home" rule: each requirement lives in one spec, others link to it. A full review surfaced 10 actionable issues — three architecture-level (audit taxonomy, governed-asset lifecycle, redaction enforcement), four mid-level deduplication/reconciliation issues, and three smaller corrections.

This design fixes all 10 in one coherent pass, plus a small set of related spec-by-spec nits found during the review.

## 2. Non-Goals for This Pass

The following are explicitly out of scope and should not be added in this revision:

- New deletion / data-subject-rights spec (only a one-line "out of scope for MVP" pointer in [09](../../specs/platform/09-storage-evidence.md))
- Cost controls / token budgets per app
- Granular permission splits beyond what already exists (e.g., `Edit Prompt` vs `Edit App Config`) — may be flagged as a known MVP simplification but not implemented
- Full FastAPI public-surface spec
- Component diagram in [01-system-architecture.md](../../specs/platform/01-system-architecture.md) (intentionally lightweight)
- Any behavioral or scope change to the platform itself — this is a spec-clarity pass, not a re-scoping

## 3. Architecture Decisions

### 3.1 Audit-Event Taxonomy — Hybrid

**Decision.** [07-governance-registry.md](../../specs/platform/07-governance-registry.md) keeps its canonical rollup catalog (`human_review.updated`, `write_action.updated`, `output.generated`, etc.). It gains one new appendix-style section: a **Domain-Action Reference Table** that lists every dotted name used in [04](../../specs/platform/04-document-review-assistant.md), [06](../../specs/platform/06-model-tool-access-gateway.md), and [10](../../specs/platform/10-human-review-workflow.md) and maps each one to its canonical event type and `metadata.action` value.

Per-spec event lists in [04](../../specs/platform/04-document-review-assistant.md), [06](../../specs/platform/06-model-tool-access-gateway.md), and [10](../../specs/platform/10-human-review-workflow.md) are rewritten so each item shows the canonical mapping inline:

```text
- human_review.approved  →  canonical: human_review.updated · metadata.action: approved
- model.called          →  canonical: model.called · metadata.action: called
- review_profile.created →  canonical: app.updated · metadata.action: review_profile.created
```

**Why this option.** The canonical rollups have real query value (one filter for "all human review activity"). Promoting every dotted name to a top-level canonical type would bloat the catalog and lose that abstraction. A shorthand-only approach risks drift across four specs. The hybrid table is a one-time addition that prevents the parallel-taxonomy bug for good.

**Net additions.**

- `app.updated` actions extended to include `review_profile.created`, `review_profile.updated`
- Domain-Action Reference Table at the end of [07](../../specs/platform/07-governance-registry.md)

### 3.2 Governed-Asset Lifecycle — Single Definition in [07](../../specs/platform/07-governance-registry.md)

**Decision.** Add a new section **Governed Asset Lifecycle** to [07-governance-registry.md](../../specs/platform/07-governance-registry.md) defining the canonical set of states:

- `draft`
- `ready_for_uat`
- `approved_for_production`
- `deprecated`
- `superseded`
- `retired`

Define allowed transitions, supersession behavior, and the canonical audit event for each transition (using the mapping table from §3.1).

Not every asset type uses every state. Each asset's lifecycle section declares which states apply:

- AI App Contract: `draft → ready_for_uat → approved_for_production → deprecated → retired`
- AI Risk Card: `draft → ready_for_uat → approved_for_production → superseded`
- Prompt Version: `draft → ready_for_uat → approved_for_production → superseded → retired`
- Review Profile Version: `draft → ready_for_uat → approved_for_production → superseded → retired`

Rewrite [03-ai-app-contract.md](../../specs/platform/03-ai-app-contract.md) "Contract Status" and [08-risk-security-access.md](../../specs/platform/08-risk-security-access.md) "Risk Card Lifecycle" to reference this section. Add short references in [03](../../specs/platform/03-ai-app-contract.md) (Prompt Version section) and [04](../../specs/platform/04-document-review-assistant.md) (Review Profile Contract section) to make clear that prompts and profiles follow the same lifecycle.

**Why this option.** The lifecycle is already implicitly identical across all governed assets. Defining it once means new asset types inherit it for free, and we avoid the current situation where prompts and review-profiles are called "governed" without a lifecycle anywhere.

### 3.3 Redaction — Policy in [08](../../specs/platform/08-risk-security-access.md), Enforcement Distributed

**Decision.** Risk Card is the single declaration of what's sensitive. Enforcement is at each write/outbound boundary.

[08-risk-security-access.md](../../specs/platform/08-risk-security-access.md) gains a new subsection **Sensitive Data Declaration** with these fields per Risk Card:

- list of sensitive output/payload field names or paths
- per-field redaction level: `redact_to_marker`, `reference_only`, `drop`
- whether the field may appear in audit metadata
- whether the field may appear in dashboard metrics
- whether the field may be exported as part of an evaluation example

[06-model-tool-access-gateway.md](../../specs/platform/06-model-tool-access-gateway.md) extends its existing secret-scanning subsection: "The gateway also enforces Risk-Card-declared redaction policy on inbound payloads, outbound model/tool inputs, audit metadata, and any MLflow trace metadata it observes. Redaction is applied before persistence."

[09-storage-evidence.md](../../specs/platform/09-storage-evidence.md) gains one paragraph: "Apps and templates that write directly to MLflow trace metadata, dashboard metrics, or evaluation exports must apply Risk-Card-declared redaction policy before writing. Direct writes are allowed but must use the same redaction utility as the gateway path."

**Why this option.** Secret scanning is already gateway-owned with the same model. Risk Card already owns "what is sensitive." This decision just makes the cross-spec wiring explicit. It also preserves the existing pattern where apps log MLflow directly without forcing all MLflow writes through the gateway.

### 3.4 Production Readiness & Hard Gates — [12](../../specs/platform/12-release-cicd-rollback.md) Canonical for Both

**Decision.** [12-release-cicd-rollback.md](../../specs/platform/12-release-cicd-rollback.md) is the single source of truth for the production readiness checklist *and* the hard-gate list summary.

Changes:

- [12](../../specs/platform/12-release-cicd-rollback.md) absorbs the production readiness checklist from [08](../../specs/platform/08-risk-security-access.md) as its canonical version
- [12](../../specs/platform/12-release-cicd-rollback.md) drops its restated hard-gate list (currently at lines 73-81) and links to [11](../../specs/platform/11-evaluation-feedback-loop.md)'s gate-policy table
- [08](../../specs/platform/08-risk-security-access.md)'s "Production Readiness Checklist" is reduced to risk-specific items (those not already in [12](../../specs/platform/12-release-cicd-rollback.md)) and gains a clear "Canonical home: [12](../../specs/platform/12-release-cicd-rollback.md)" link
- [11](../../specs/platform/11-evaluation-feedback-loop.md)'s gate table remains canonical for evaluation gates

[12](../../specs/platform/12-release-cicd-rollback.md) also gains:

- One sentence asserting **release-record immutability** after approval
- A **secret-scanning CI gate** entry in the CI/CD Requirements list

**Why this option.** Release is the gating moment. Co-locating the checklist and the gate summary with the release process means engineers can answer "what do we need before promoting?" from a single spec.

## 4. Per-File Changes

### [README.md](../../specs/platform/README.md)

- Update the "Canonical Requirement Rule" section's example list to include:
  - Governed-asset lifecycle lives in [07](../../specs/platform/07-governance-registry.md)
  - Production readiness checklist lives in [12](../../specs/platform/12-release-cicd-rollback.md)
  - Domain-action audit mapping lives in [07](../../specs/platform/07-governance-registry.md)
  - Sensitive Data Declaration lives in [08](../../specs/platform/08-risk-security-access.md)

### [02-intake-contract.md](../../specs/platform/02-intake-contract.md)

- Line ~199: replace "only runnable or hardened templates" with "only `runnable_template` maturity" to align with the controlled values defined at line ~135.
- Add a cross-link to the new lifecycle section in [07](../../specs/platform/07-governance-registry.md) where the intake status model is introduced.

### [03-ai-app-contract.md](../../specs/platform/03-ai-app-contract.md)

- Rewrite the "Contract Status" subsection to reference [07](../../specs/platform/07-governance-registry.md)'s Governed Asset Lifecycle and only list contract-specific transition notes.
- Move the "source of truth for processing state / review status / evaluation marker" lines from Section 7 (Evidence) to Section 11 (Storage). Section 7 retains evidence display rules only.
- In the YAML template: keep `risk_reviewer` under `owners` only; remove the duplicate placement implied under `app_identity`.
- In the "Prompt Version" subsection, add: "Prompt versions follow the Governed Asset Lifecycle in [07](../../specs/platform/07-governance-registry.md)."

### [04-document-review-assistant.md](../../specs/platform/04-document-review-assistant.md)

- Replace all JSON placeholder strings of the form `"foo": "foo"` with `<foo>` markers (e.g., `"workflow_run_id": "<workflow_run_id>"`).
- Add a one-sentence note after the structured output schema: "Top-level `evidence_chunk_ids` and `confidence` are workflow-level summaries; per-section evidence and confidence are authoritative for that section."
- Rewrite the "Required app-specific audit events" list (lines 316-336) to use the canonical-mapping format from §3.1.
- In the "Review Profile Contract" subsection, add: "Profile versions follow the Governed Asset Lifecycle in [07](../../specs/platform/07-governance-registry.md)."

### [05-template-blueprints.md](../../specs/platform/05-template-blueprints.md)

- Add one sentence at the end of "Blueprint Boundary": "Starter blueprints are not required to satisfy [04](../../specs/platform/04-document-review-assistant.md) acceptance criteria; that gate applies only to the runnable Document Review Assistant. Blueprint acceptance is satisfied by the artifacts listed in this spec."

### [06-model-tool-access-gateway.md](../../specs/platform/06-model-tool-access-gateway.md)

- Add a "Trusted Environment Derivation" note: "The gateway derives the trusted environment value from the deployment manifest or signed runtime configuration, not from request headers or caller-supplied fields. If the trusted environment cannot be determined, requests must fail closed."
- Extend the existing secret-scanning subsection per §3.3 to cover Risk-Card redaction enforcement.
- Rewrite the "Required Audit Events" list using the canonical-mapping format from §3.1.

### [07-governance-registry.md](../../specs/platform/07-governance-registry.md)

- Add a new **Governed Asset Lifecycle** section per §3.2.
- Add a new **Domain-Action Reference Table** appendix per §3.1.
- Add a **Related Specs** section (currently missing — every other spec has one).
- Verify the file has not been truncated; restore any missing trailing content found during the edit.
- Extend the `app.updated` canonical row to include `review_profile.created` and `review_profile.updated` in its example `metadata.action` values.

### [08-risk-security-access.md](../../specs/platform/08-risk-security-access.md)

- Rewrite "Risk Card Lifecycle" to reference [07](../../specs/platform/07-governance-registry.md)'s Governed Asset Lifecycle. Keep Risk-Card-specific status definitions (e.g., "Superseded") that aren't covered by the generic states.
- Add the **Sensitive Data Declaration** subsection per §3.3.
- In the Risk Card YAML template, replace `audit_event_requirements:` with `additional_audit_requirements:` and a one-line comment clarifying the canonical event catalog is in [07](../../specs/platform/07-governance-registry.md).
- Reduce the "Production Readiness Checklist" to risk-specific items and add a "Canonical home: [12](../../specs/platform/12-release-cicd-rollback.md)" pointer.

### [09-storage-evidence.md](../../specs/platform/09-storage-evidence.md)

- Add the direct-write redaction paragraph per §3.3.
- Add one sentence: "Deletion and data-subject-rights handling are out of scope for the MVP and are deferred to a future spec. Apps must still respect Risk-Card retention rules."

### [10-human-review-workflow.md](../../specs/platform/10-human-review-workflow.md)

- Rewrite the "Required human review audit events" list using the canonical-mapping format from §3.1. No other structural changes.

### [11-evaluation-feedback-loop.md](../../specs/platform/11-evaluation-feedback-loop.md)

- Split the "Soft gates" list into two named sub-groups:
  - **Evaluation-pack soft gates**: hallucination/factuality, token/cost estimate (sourced from eval runs)
  - **Production-monitoring soft gates**: approval rate, correction rate, reviewer feedback trends (sourced from Supabase production review records)
- Add one sentence: "The 20-case minimum is a floor; apps should grow the dataset as they accumulate reviewed examples."

### [12-release-cicd-rollback.md](../../specs/platform/12-release-cicd-rollback.md)

- Absorb the production readiness checklist as canonical (consolidate from [08](../../specs/platform/08-risk-security-access.md)).
- Drop the restated hard-gate list (lines 73-81). Replace with: "Canonical hard-gate definitions live in [11](../../specs/platform/11-evaluation-feedback-loop.md). Release promotion verifies the hard gates from the release-linked evaluation run."
- Add release-record immutability statement: "Approved release records are immutable. Changes after approval require a new release record."
- Add **secret-scanning CI gate** to the CI/CD Requirements list.

### [13-dashboard-business-value.md](../../specs/platform/13-dashboard-business-value.md)

- Update the time-saved formula to clarify per-app vs per-profile baseline: "Baseline manual minutes are configured per app, optionally per profile when the app has multiple workflow variants. The dashboard uses the most specific baseline available."
- Define audit-coverage as a numeric ratio in the metric dictionary: "Required audit events emitted for release-critical actions, divided by required audit events expected for the same actions. Value in [0.0, 1.0]; production requires 1.0."

## 5. Cross-Cutting Acceptance Criteria

The edits are complete and acceptable when:

1. Every domain-action audit name used in [04](../../specs/platform/04-document-review-assistant.md), [06](../../specs/platform/06-model-tool-access-gateway.md), and [10](../../specs/platform/10-human-review-workflow.md) appears in the [07](../../specs/platform/07-governance-registry.md) Domain-Action Reference Table.
2. [07](../../specs/platform/07-governance-registry.md) Governed Asset Lifecycle is referenced (not duplicated) by [03](../../specs/platform/03-ai-app-contract.md), [04](../../specs/platform/04-document-review-assistant.md), and [08](../../specs/platform/08-risk-security-access.md).
3. Production readiness checklist exists only in [12](../../specs/platform/12-release-cicd-rollback.md); [08](../../specs/platform/08-risk-security-access.md) lists only risk-specific items and links to [12](../../specs/platform/12-release-cicd-rollback.md).
4. Hard-gate definitions exist only in [11](../../specs/platform/11-evaluation-feedback-loop.md); [12](../../specs/platform/12-release-cicd-rollback.md) links to them.
5. Sensitive Data Declaration is defined in [08](../../specs/platform/08-risk-security-access.md); enforcement is asserted in [06](../../specs/platform/06-model-tool-access-gateway.md) and [09](../../specs/platform/09-storage-evidence.md).
6. [07](../../specs/platform/07-governance-registry.md) has a Related Specs section and no truncation.
7. JSON examples in [04](../../specs/platform/04-document-review-assistant.md) use `<placeholder>` markers, not value-equals-name strings.
8. [12](../../specs/platform/12-release-cicd-rollback.md) asserts release-record immutability and lists a secret-scanning CI gate.
9. [11](../../specs/platform/11-evaluation-feedback-loop.md) soft gates are split into eval-pack and production-monitoring groups.
10. [13](../../specs/platform/13-dashboard-business-value.md) baseline granularity and audit-coverage formula are explicit.
11. README's canonical-home examples include the new canonical homes.
12. No spec's scope, phase model, or non-goals are altered.

## 6. Implementation Notes

- Edits should be done file-by-file in roughly the order listed above. [07](../../specs/platform/07-governance-registry.md) edits go first because every other spec links into the new sections it adds.
- After all edits, do a final pass to verify every link and cross-reference still resolves and every claim in §5 is true.
- No code changes are required by this design — spec edits only.

## 7. Open Questions

None. All design decisions were resolved during brainstorming. Any new questions surfaced during implementation should be brought back to brainstorming rather than decided ad-hoc.
