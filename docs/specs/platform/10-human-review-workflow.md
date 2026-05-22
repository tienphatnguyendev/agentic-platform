# Human Review Workflow

## Purpose

This spec owns the human review UI behavior, reviewer workflow, output decision flow, correction capture, evaluation-example marking, and write-action confirmation workflow for hardened apps.

Risk-level review requirements live in `08-risk-security-access.md`.

Write-action tool policy and gateway enforcement live in `06-model-tool-access-gateway.md`.

## Scope

The human review workflow covers two governed decision types:

1. AI output review: a reviewer approves, rejects, corrects, comments on, or requests changes to an AI-generated structured output.
2. Write-action confirmation: a reviewer confirms or rejects a proposed write action before the gateway can execute it.

This spec defines reviewer-facing workflow behavior and review records. It does not define risk-level policy, full database schema, model/tool gateway internals, or evaluation dataset lifecycle.

## Requirement Levels

| Phase label | Review requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The Document Review app includes a Streamlit review UI with queue, detail view, evidence inspection, approve/reject/correct/request/comment actions, and evaluation marking. | Review records and audit events from a sample run. |
| Phase 2 governed MVP | Reviewer permissions, assigned reviewer groups, policy/risk snapshots, correction records, and evaluation candidate records are governed and auditable. | Supabase review records linked to workflow run, policy version, trace ID, and canonical audit events. |
| Production gate | Medium/high-risk business consumption is blocked until required review status and named approval are satisfied. | Release evidence showing review policy enforcement and approved review state for production workflows. |

## Streamlit Review UI

Each runnable template or hardened app should include a ready-made Streamlit review UI. Starter blueprints may include review UI requirements and configuration outlines without implementing a runnable UI.

Business users should mainly interact through this UI, not through code, direct API calls, or infrastructure tools.

The UI should be reusable across hardened apps with app-specific configuration for output fields, evidence display, reviewer roles, and allowed actions.

### Required UI Areas

The Streamlit review UI must include:

- reviewer queue
- workflow detail view
- structured output view
- source/evidence view
- review action panel
- correction editor where correction is allowed
- write-action confirmation panel where write actions are enabled
- review history
- workflow status view

### Reviewer Queue

The reviewer queue should show work items the signed-in reviewer is authorized to review.

Queue rows should include:

- workflow run ID
- app name and namespace
- environment
- review type: AI output review or write-action confirmation
- review status
- risk level
- profile or workflow type where applicable
- submitter or uploader
- assigned reviewer or reviewer group where applicable
- created timestamp
- age or waiting time
- trace ID where available

The queue should support filtering by environment, app, status, risk level, and assigned reviewer or group.

### Workflow Detail View

The workflow detail view should show enough context for a reviewer to make a decision without leaving the governed UI.

For AI output review, the detail view must show:

- input metadata
- structured AI output
- confidence fields where available
- findings, missing items, risk flags, recommendations, or app-specific output sections
- current workflow state
- required review requirement from the app contract or Risk Card
- linked prompt version and model trace ID where available

For write-action confirmation, the detail view must show:

- target system
- target asset or record reference where applicable
- proposed action
- payload or proposed change
- expected effect
- app namespace
- tool namespace
- environment
- risk level
- proposing actor
- linked workflow run ID
- linked trace ID where available

### Evidence And Source Inspection

Apps that use documents, policies, or knowledge sources must let reviewers inspect source/evidence from the review UI.

For document workflows, evidence display must use document chunk IDs. The reviewer should be able to see which chunks support each summary, extracted field, finding, risk flag, and recommendation where applicable.

The UI must not expose documents, chunks, traces, or evidence outside the actor's app, environment, and role permissions.

## Review Permissions

AI output reviewer actions require the `Review Output` permission defined in `07-governance-registry.md`. Write-action confirmations require `Confirm Write Action`.

Access decisions must consider:

```text
user + app + environment + asset + risk level
```

For enforcement, this maps to the canonical access tuple in `07-governance-registry.md`: `actor + app + environment + asset + action + risk level + policy version`.

The UI must fail closed when the reviewer lacks permission, the workflow run belongs to another environment, the app contract does not allow the action, or the workflow state is no longer reviewable.

Production review must use SSO/RBAC as defined in `08-risk-security-access.md`.

## AI Output Review Actions

Authorized reviewers may:

- approve output
- reject output
- request correction
- submit corrected output
- comment on output
- mark as evaluation example
- view source/evidence
- view workflow status

### Approve Output

Approval means the reviewer accepts the output for the use allowed by the app contract and risk policy.

Approval must record reviewer identity, timestamp, workflow run ID, environment, review comments where provided, and linked trace ID where available.

For high-risk workflows, approval must capture the named approver required by the app Risk Card.

### Reject Output

Rejection means the output must not be used as the accepted business result.

Rejection must require a reviewer reason. The rejected output should remain linked to the workflow run for audit, quality analysis, and possible evaluation use.

### Request Correction

Requesting correction means the reviewer sends the workflow back for changes before approval or rejection.

Correction requests should capture the requested change, affected output fields or sections where applicable, reviewer comments, and the actor expected to perform the correction.

The app contract must specify which correction modes are allowed: reviewer-edited output, uploader resubmission, or a new AI generation run. Uploader resubmission and model regeneration must create a linked child run or retry record rather than overwriting the original generated output.

### Submit Corrected Output

Corrected output is a reviewer-supplied or reviewer-edited version of the AI output.

Corrections must preserve:

- original generated output
- corrected output
- fields or sections changed
- reviewer identity
- correction timestamp
- reason or comment where provided
- evidence chunk IDs retained or changed where applicable

Corrected outputs remain human decisions, not new model outputs, unless the app explicitly starts a new AI generation run.

### Comment On Output

Comments let reviewers provide feedback without changing the workflow decision.

Comments must be stored with actor, timestamp, workflow run ID, environment, and visibility scope.

### Mark As Evaluation Example

Reviewers can mark approved, rejected, or corrected outputs as evaluation examples.

Marking an output as an evaluation example must preserve the original input, generated output, corrected output where applicable, evidence chunk IDs, reviewer decision, review comments where applicable, and linked workflow run.

The evaluation feedback lifecycle is defined in `11-evaluation-feedback-loop.md`.

Evaluation marking is an orthogonal marker/event, not a replacement for the business review decision. An approved output remains approved after it is marked as an evaluation candidate; a rejected output remains rejected.

## AI Output Review State Model

The review state model must be explicit and testable.

Minimum AI output review statuses:

- `pending_human_review`
- `approved`
- `rejected`
- `correction_requested`
- `corrected`
- `archived`

Required state transition behavior:

| From state | Allowed next states |
|---|---|
| `pending_human_review` | `approved`, `rejected`, `correction_requested`, `corrected`, `archived` |
| `correction_requested` | `corrected`, `rejected`, `archived` |
| `corrected` | `approved`, `rejected`, `archived` |
| `approved` | `archived` |
| `rejected` | `archived` |
| `archived` | no normal next state |

Each state transition must store actor, timestamp, previous state, next state, workflow run ID, environment, and decision reason where applicable.

Marking an evaluation candidate writes `evaluation_marker`, candidate metadata, and `evaluation.example_marked` audit data without changing `review_status`.

Structured output validation failures must not move to `pending_human_review` or `approved`.

## Write-Action Confirmation

Write-action confirmation is part of the governed human review workflow.

The model or app may propose a write action, but the gateway must execute only actions that are explicitly allowed by policy and confirmed by an authorized reviewer.

Write-action policy, gateway checks, and execution requirements live in `06-model-tool-access-gateway.md`.

### Write-Action Confirmation UI

The reviewer must see:

- target system
- proposed action
- payload or proposed change
- expected effect
- app namespace
- tool namespace
- environment
- risk level
- proposer or workflow actor
- workflow run ID
- trace ID where available
- current policy decision

The reviewer must explicitly confirm or reject the write action. Confirmation must not be inferred from viewing the item, commenting, or approving an unrelated AI output.

### Write-Action States

Minimum write-action confirmation states:

- `write_action_proposed`
- `write_action_confirmation_required`
- `write_action_confirmed`
- `write_action_rejected`
- `write_action_expired`
- `write_action_execution_failed`
- `write_action_executed`

Required state transition behavior:

| From state | Allowed next states |
|---|---|
| `write_action_proposed` | `write_action_confirmation_required`, `write_action_rejected`, `write_action_expired` |
| `write_action_confirmation_required` | `write_action_confirmed`, `write_action_rejected`, `write_action_expired` |
| `write_action_confirmed` | `write_action_executed`, `write_action_execution_failed` |
| `write_action_rejected` | no normal next state |
| `write_action_expired` | no normal next state |
| `write_action_execution_failed` | no normal next state unless a new proposal is created |
| `write_action_executed` | no normal next state |

The gateway must not execute a write action from `write_action_proposed`, `write_action_confirmation_required`, `write_action_rejected`, `write_action_expired`, or `write_action_execution_failed`.

### Write-Action Confirmation Records

Write-action confirmation records must preserve:

- proposed action ID
- workflow run ID
- app namespace
- tool namespace
- environment
- risk level
- target system
- payload reference or redacted payload
- expected effect
- proposer actor ID
- reviewer actor ID
- reviewer decision
- decision timestamp
- trace ID where available
- execution result where applicable
- linked audit event IDs

Sensitive payloads should be redacted or referenced according to the sensitive data controls in `08-risk-security-access.md`.

## Review Records

Review actions must be stored as workflow truth in Supabase and linked to AI behavior evidence where applicable.

Review records should preserve enough information to reconstruct who decided what, when, in which environment, and against which output, evidence, policy, and trace.

Review records should include a record version, updated timestamp, or equivalent concurrency token so stale submissions can be rejected when another reviewer has already changed the workflow.

Minimum review record fields:

- review ID
- workflow run ID
- review target ID, such as output ID or proposed action ID
- review type
- app namespace
- environment
- risk level where applicable
- reviewer actor ID
- reviewer role or group
- decision
- previous state
- next state
- decision reason or comment where applicable
- corrected output reference where applicable
- evidence references where applicable
- prompt version where applicable
- trace ID where available
- created timestamp
- linked audit event IDs

Detailed physical database schema is out of scope for this spec. Supabase remains the source of truth for workflow state, review status, review records, and audit events.

MLflow may store links to review records or exported human feedback for evaluation and AI behavior analysis, but MLflow is not the source of truth for review status.

## Audit Events

Every review decision must emit an audit event following the canonical event schema in `07-governance-registry.md`.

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

## Error Handling

The review workflow must fail safely.

Required behavior:

- unauthorized reviewers cannot view or act on review items
- stale review submissions must fail if the workflow state changed after the reviewer loaded the item
- invalid state transitions must fail closed
- missing evidence required by the app contract must block approval
- missing reviewer reason must block rejection where rejection reason is required
- write actions must not execute without explicit confirmation
- write-action confirmation must fail if policy, app, environment, tool, or risk checks no longer allow the action
- failed review actions must preserve enough error metadata for technical owners without exposing secrets

No failed, unauthorized, or stale review action may present the workflow as approved, confirmed, production-ready, or executed.

## Dashboard Signals

Human review workflow records should support dashboard reporting for:

- pending review count
- approval rate
- rejection rate
- correction rate
- average review time
- review throughput
- write-action confirmation count
- write-action rejection rate
- evaluation-example marking count

Business dashboard requirements live in `13-dashboard-business-value.md`.

## Acceptance Criteria

The human review workflow is MVP-ready when:

1. Each runnable template or hardened app includes a Streamlit review UI.
2. Reviewers can see only review items they are authorized to review.
3. Reviewers can inspect structured output and evidence before deciding.
4. Reviewers can approve, reject, request correction, submit corrections, comment, and view workflow status.
5. Reviewers can mark approved, rejected, or corrected outputs as evaluation examples.
6. AI output review state transitions are stored in Supabase.
7. Review decisions preserve reviewer identity, timestamp, environment, workflow run ID, and decision reason where applicable.
8. Review decisions emit required audit events.
9. Review records link to trace IDs where available.
10. Write-action proposals require explicit reviewer confirmation before execution.
11. Write-action confirmations preserve target system, proposed action, payload reference, expected effect, policy context, reviewer decision, and execution result where applicable.
12. Stale, unauthorized, invalid, or policy-disallowed review actions fail closed.
13. MLflow receives review links or exported feedback only as AI behavior evidence, not as the source of truth.

## Non-Goals

This spec does not define:

- full physical database schema
- full Streamlit visual design
- global audit log UI
- risk-level classification rules
- release approval gates
- model/tool gateway internals
- full evaluation dataset lifecycle
- external client-facing review workflows

## Related Specs

- Standard app contract: `03-ai-app-contract.md`
- Document Review Assistant output contract: `04-document-review-assistant.md`
- Model and tool access gateway: `06-model-tool-access-gateway.md`
- Governance permissions and audit events: `07-governance-registry.md`
- Risk and review expectations: `08-risk-security-access.md`
- Storage and evidence boundary: `09-storage-evidence.md`
- Evaluation feedback loop: `11-evaluation-feedback-loop.md`
- Dashboard visibility: `13-dashboard-business-value.md`
