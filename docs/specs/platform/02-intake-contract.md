# Intake Contract

## Purpose

The governed intake layer converts a promising Claude-first prototype into a governable candidate for hardening.

This spec owns the intake workflow, Prototype Spec fields, approval-for-hardening gate, and downstream handoff package. AI Risk Card requirements live in `08-risk-security-access.md`.

Approval for hardening is not approval for production. Production readiness, release approval, CI/CD, and rollback requirements live in `12-release-cicd-rollback.md`.

## MVP Boundary

The MVP intake layer should be lightweight but governed.

It is not:

- a full self-service platform portal
- an informal concierge process with no durable record
- a production release approval process
- a replacement for the AI Risk Card
- a detailed app implementation plan

It can start as a structured form, registry entry, or controlled workflow as long as it produces the required intake record and handoff package.

## Requirement Levels

| Phase label | Intake requirement | Required evidence |
|---|---|---|
| Phase 1 demo | A sample Prototype Spec can explain the Document Review demo without relying on Claude chat history. | Sample Prototype Spec or fixture linked to the demo app. |
| Phase 2 governed MVP | Every hardening candidate has a governed intake record, completed Prototype Spec, initial AI Risk Card, selected template maturity, owners, and risk-review signoff before hardening begins. | Intake registry record with status history, risk reviewer identity, and handoff package. |
| Production gate | Production release links back to the approved intake package but is not approved by intake alone. | Release record linking approved AI App Contract, approved production AI Risk Card, and originating intake record. |

## Intake Workflow

Intake records use a status model specific to intake; they do not follow the Governed Asset Lifecycle in `07-governance-registry.md` because they are workflow-process records, not governed assets that promote across environments. Use the statuses below.

The MVP uses these intake statuses:

| Status | Meaning |
|---|---|
| Submitted | A business user or AI Enablement team member has proposed a Claude prototype for review. |
| Triaged | AI Enablement has confirmed the request is in scope for the platform and identified missing intake information. |
| Needs clarification | Required details are missing, unclear, or inconsistent. The intake record returns to triage after the owner supplies the missing information. |
| Risk review | The initial AI Risk Card and risk factors are being reviewed using `08-risk-security-access.md`. |
| Approved for hardening | The intake package is complete enough for the AI Enablement team to start hardening the prototype into a governed internal app. |
| Deferred | The prototype may be valuable, but it is not ready for MVP hardening because of timing, unclear business value, unsupported workflow type, unresolved risk, or missing owner commitment. |
| Rejected | The prototype is out of scope, duplicates an existing capability, cannot meet governance requirements, or does not justify hardening. |

The normal path is:

```text
submitted -> triaged -> risk review -> approved for hardening
```

The clarification path is:

```text
triaged -> needs clarification -> triaged
```

Final intake states are:

- approved for hardening
- deferred
- rejected

## Roles And Decision Rights

### Business Owner

The business owner is accountable for:

- business problem definition
- target users
- representative examples and source material
- expected business value
- success metrics
- reviewer commitment where human review is required

### Technical Owner

The technical owner is accountable for:

- feasibility of hardening the workflow
- template fit
- expected runtime path
- integration and data access assumptions
- technical follow-through after intake approval

### AI Enablement Lead

The AI Enablement lead owns intake completeness and the decision to move an intake record to `approved for hardening`.

Before approving, the AI Enablement lead must confirm that:

- the Prototype Spec is complete enough for hardening
- a business owner is assigned
- a technical owner is assigned
- a template has been selected
- the selected template is mature enough for the target phase
- the initial AI Risk Card exists
- initial risk review has been performed
- the risk reviewer has confirmed that the AI Risk Card is complete enough for hardening
- the workflow is inside the MVP platform boundary

### Risk Reviewer

The risk reviewer provides the initial risk review and confirms that the AI Risk Card is complete enough for hardening. The canonical risk rubric and AI Risk Card fields live in `08-risk-security-access.md`.

## Required Intake Artifacts

An intake record must include:

- Prototype Spec
- initial AI Risk Card
- business owner
- technical owner
- use case category
- selected template
- selected template maturity
- expected input type
- expected output type
- data sensitivity level
- tool access requirement
- human review requirement
- release target
- known risks
- success metrics

These artifacts may be stored as a structured document, registry metadata, or workflow record. The MVP does not require a custom intake portal.

### Controlled Intake Values

| Field | Controlled values or canonical source |
|---|---|
| Use case category | `document_review`, `internal_knowledge_rag_blueprint`, `structured_workflow_blueprint`, or a future category approved by the AI Enablement lead. |
| Selected template maturity | `runnable_template`, `starter_blueprint`, `future_template`. |
| Expected input type | `text`, `document`, or `text_and_document` for MVP. |
| Expected output type | `structured_extraction`, `review_summary`, `classification`, `recommendation`, `draft_response`, or app-specific structured schema. |
| Data sensitivity level | Risk classification values are canonical in `08-risk-security-access.md`. |
| Tool access requirement | `none`, `read_only`, `write_action_requested`, or `future_tooling_required`; tool policy is canonical in `06-model-tool-access-gateway.md`. |
| Human review requirement | Risk-level review expectations are canonical in `08-risk-security-access.md`. |
| Release target | `phase_1_demo`, `phase_2_governed_mvp`, or `production_gate`. |

## Prototype Spec Requirement

Each Claude prototype must be converted into a Prototype Spec before hardening.

The Prototype Spec should capture the business intent, current Claude workflow, expected behavior, and governance-relevant context. It should be understandable without reading the original Claude chat history.

### Prototype Spec Fields

The Prototype Spec must include:

- prototype name
- business problem
- target users
- current Claude workflow description
- input types
- output types
- expected structured output
- source documents or data used
- prompt logic summary
- required tools
- human review requirement
- expected business value
- known risks
- success metrics

### Field Guidance

| Field | Guidance |
|---|---|
| Prototype name | Use a concise working name that can later map to a governed namespace in `07-governance-registry.md`. |
| Business problem | Explain the operational problem, not only the desired AI behavior. |
| Target users | Identify who runs the workflow and who consumes the output. |
| Current Claude workflow description | Summarize the prototype steps, including manual judgment, pasted context, files, prompts, and expected user actions. |
| Input types | List expected inputs such as text, documents, forms, records, or knowledge snippets. The MVP supports text and document workflows only. |
| Output types | List expected outputs such as review summary, extracted fields, classification, recommendation, or drafted response. |
| Expected structured output | Describe required fields, formats, or validation expectations that the hardened app must implement later. |
| Source documents or data used | Identify source material, document types, systems, or datasets used by the prototype. Do not include secrets. |
| Prompt logic summary | Summarize important prompt instructions and decision logic at a level suitable for review and versioning. |
| Required tools | Identify any MCP tools, retrieval tools, or system integrations the hardened app may need. Tool policy is canonical in `06-model-tool-access-gateway.md`. |
| Human review requirement | State whether review is expected before business use and why. Risk-level review expectations are canonical in `08-risk-security-access.md`. |
| Expected business value | Describe the value hypothesis, such as time saved, quality improvement, reduced rework, or faster review cycles. |
| Known risks | List known failure modes, sensitive data concerns, compliance concerns, or operational risks. |
| Success metrics | Define the business and quality signals that will show whether hardening was worth doing. |

## Approval For Hardening

An intake record can move to `approved for hardening` only when all of these are true:

- Prototype Spec is complete.
- Initial AI Risk Card is complete enough for hardening.
- Initial risk review has been performed.
- Risk reviewer identity and signoff are recorded.
- Business owner is assigned.
- Technical owner is assigned.
- Use case category is selected.
- Template is selected.
- Template maturity is recorded and matches the target phase. For MVP production, only `runnable_template` maturity can proceed beyond `staging_uat`; `starter_blueprint` and `future_template` cannot.
- Expected input and output types are defined.
- Data sensitivity level is identified.
- Tool access requirement is identified.
- Human review requirement is identified.
- Release target is stated.
- Known risks are documented.
- Success metrics are defined.
- AI Enablement lead approves the handoff.

Approval for hardening means the prototype is ready to enter the governed hardening path. It does not mean model access, tool access, production data access, `staging_uat` promotion, or production promotion has been approved.

## Deferral And Rejection Guidance

Use `deferred` when the prototype may be worth revisiting but should not enter MVP hardening yet.

Common deferral reasons:

- business value is plausible but not yet measurable
- owner commitment is missing
- reviewer availability is unclear
- source data or documents are not ready
- risk review needs more information
- the workflow depends on a future platform capability

Use `rejected` when the prototype should not move forward through this platform path.

Common rejection reasons:

- outside the MVP text and document workflow boundary
- external client-facing use case
- unsupported audio, video, or image workflow
- requires unrestricted MCP tool access
- requires production write actions that cannot meet governance requirements
- duplicates an existing approved app or workflow
- does not justify hardening effort

## Downstream Handoff Package

When intake reaches `approved for hardening`, the handoff package should include:

- completed Prototype Spec
- initial AI Risk Card
- risk reviewer identity and signoff
- owner metadata
- selected template
- selected template maturity and target phase
- expected input and output contract notes
- data sensitivity and source material notes
- tool access and human review notes
- known risks
- release target
- success metrics

The handoff package feeds these specs:

- `03-ai-app-contract.md` for hardened app requirements
- `04-document-review-assistant.md` or `05-template-blueprints.md` for template selection
- `07-governance-registry.md` for governed asset registration and lineage
- `08-risk-security-access.md` for AI Risk Card details and risk classification
- `12-release-cicd-rollback.md` for later promotion readiness

## Acceptance Criteria

This intake contract is satisfied when:

- every hardened app starts from a completed intake record
- every hardened app has a Prototype Spec before hardening begins
- intake records use the MVP status model defined here
- approval for hardening is made by the AI Enablement lead
- approval for hardening requires every item listed in the Approval For Hardening section
- intake handoff preserves enough context to implement the AI app contract without relying on Claude chat history alone
- AI Risk Card details are linked to `08-risk-security-access.md` instead of duplicated here
- production promotion requirements are linked to `12-release-cicd-rollback.md` instead of duplicated here
