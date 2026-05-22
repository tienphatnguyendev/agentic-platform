# Document Review Assistant

## Purpose

The Document Review Assistant is the primary demo template and the only fully working MVP app.

It must also serve as a reusable implementation template for future document-review-style use cases. Engineers must implement one configurable document-review core, not three separate apps.

## Product Shape

The MVP includes:

- one runnable Document Review Assistant app
- one profile-driven document review workflow
- three sample review profiles:
  - subscription document checking
  - onboarding checklist support
  - compliance-style review assistance

Each review profile configures the same workflow with different required documents, extracted fields, checklist items, finding categories, risk flag rules, recommendation options, reviewer role defaults, and evaluation fixtures.

The app must conform to the standard AI app contract in `03-ai-app-contract.md`.

## Requirement Levels

| Phase label | Document Review requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The app runs locally with the three sample profiles, validates inputs, calls Claude only through the gateway boundary, stores workflow truth in Supabase, logs MLflow trace metadata, and supports human review. | Local Docker run, sample workflow records, MLflow trace link, and review record. |
| Phase 2 governed MVP | Profile configs, workflow runs, output schemas, policy/risk snapshots, audit events, and evaluation fixtures are versioned and registry-linked. | Governed profile config, policy version, Risk Card reference, AI App Contract reference, and evaluation run. |
| Production gate | Production use requires approved app contract, approved production Risk Card, approved release record, review gates, audit coverage, and rollback evidence. | Production release evidence defined in `12-release-cicd-rollback.md`. |

## Use Cases

- document review
- subscription document checking
- onboarding checklist support
- compliance-style review assistance
- extracted field validation

## Key Capabilities

- profile selection
- document upload
- document metadata capture
- text extraction
- document chunking with stable chunk IDs
- structured extraction and review
- evidence/source display using document chunk IDs
- human review
- correction capture
- audit event emission
- evaluation set creation
- MLflow trace logging

## MVP Input Constraints

- supported content type: text and document workflows only
- maximum document upload size: 50 MB per file
- document metadata and Supabase-managed storage references stored in Supabase
- unsupported file types must be rejected before AI processing
- unknown review profiles must be rejected before document processing
- every workflow run must include app, environment, owner, uploader, profile, and prompt version metadata

The MVP must support plain text and common document formats that can be reliably converted to text in the target runtime. Exact parser/library choices are implementation details, but the app must fail safely when text extraction is unavailable or incomplete.

## Runtime Boundary

The app must expose:

- FastAPI backend endpoints for workflow operations
- Streamlit internal UI for upload, review, correction, and evidence inspection
- Supabase integration for workflow truth
- MLflow integration for AI behavior evidence
- approved Claude route for model access

The app must not call Claude through personal workspaces, personal API keys, local secrets, or shared credentials. Model and tool access requirements are defined in `06-model-tool-access-gateway.md`.

## Core Workflow

The app must implement the following flow:

1. User selects a review profile and uploads document files.
2. App validates file type, file size, environment, owner, uploader, prompt version, and profile config.
3. App stores document file metadata and file references in Supabase.
4. App extracts text from accepted documents.
5. App chunks extracted text and stores chunk metadata with stable chunk IDs.
6. App calls the gateway model-call contract with the selected profile, relevant chunks, prompt version, approved model route, and structured output schema.
7. App validates the AI response against the structured output contract.
8. App stores workflow state, structured output, review status, evidence links, and audit events in Supabase.
9. App logs prompt version, model call metadata, trace IDs, chunk references, and AI behavior evidence in MLflow.
10. Reviewer opens the Streamlit review UI, checks evidence, approves, rejects, corrects, or requests changes.
11. Reviewer can mark reviewed outputs as evaluation examples.

Supabase is the operational source of truth. MLflow is the AI behavior and evaluation evidence layer. See `09-storage-evidence.md`.

The Document Review Assistant must use the normalized core plus JSON snapshot storage pattern defined in `09-storage-evidence.md`. App-specific profile configs, policy/risk snapshots, structured outputs, validation errors, and corrected outputs may be stored as JSON snapshots, but workflow state, review status, evaluation marker, document metadata, chunk IDs, trace IDs, and audit events must remain queryable as normalized Supabase records.

## Review Profile Contract

Each review profile must be represented as versioned configuration.

Required profile fields:

```json
{
  "profile_id": "subscription_document_checking",
  "profile_version": "v1",
  "active": true,
  "allowed_environments": ["dev", "staging_uat"],
  "display_name": "Subscription Document Checking",
  "description": "Review subscription documents for required fields, missing items, and risk flags.",
  "output_schema_version": "document_review_output_v1",
  "risk_default": "medium",
  "reviewer_group": "business_reviewer",
  "config_hash": "sha256:...",
  "allowed_file_types": ["pdf", "docx", "txt"],
  "document_manifest": [],
  "required_fields": [],
  "optional_fields": [],
  "checklist_items": [],
  "finding_categories": [],
  "risk_flag_rules": [],
  "recommendation_options": [],
  "default_reviewer_role": "business_reviewer",
  "evaluation_fixtures": []
}
```

Profile config changes are release-relevant and must be auditable.

Review profile versions follow the canonical Governed Asset Lifecycle in `07-governance-registry.md`. Review profile versions use these states: `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired`.

Profile arrays must use stable item IDs so outputs, corrections, and evaluation fixtures can reference the exact profile rule or field. The document manifest should define required and optional document types, accepted filename/content mappings, min/max counts, duplicate handling, and whether partial uploads fail validation or continue with missing-item findings.

## Workflow Run Input Contract

Each workflow run must include:

- `app_namespace`
- `app_id`
- `environment`
- `profile_id`
- `profile_version`
- `prompt_version`
- `risk_level`
- `risk_card_id`
- `policy_version`
- review requirement
- reviewer group
- named approver where required
- uploader identity
- business owner
- technical owner
- uploaded document metadata
- optional business context fields

The app must reject a workflow run when:

- the profile is unknown or inactive
- the profile version is not allowed in the selected environment
- required owner or environment metadata is missing
- any document exceeds 50 MB
- any document has an unsupported content type
- the selected prompt version is unavailable
- the uploader lacks permission to create a run in the selected environment
- the policy/risk snapshot cannot be persisted

Access, environment binding, and permission decisions are governed by `07-governance-registry.md` and `08-risk-security-access.md`.

At workflow creation, the app should persist the effective profile config snapshot, policy snapshot, and risk snapshot used for the run. Later profile, policy, or Risk Card changes must not rewrite the historical run context.

## Document Processing Requirements

For every accepted document, the app must track:

- document ID
- workflow run ID
- profile ID and version
- environment
- uploader identity
- original filename
- content type
- file size
- storage reference
- extraction status
- chunking status
- created timestamp

Chunk IDs must be stable within a workflow run and suitable for evidence display. A chunk record must include:

- chunk ID
- document ID
- workflow run ID
- chunk order
- text span or page/section metadata where available
- extracted text
- storage reference or hash where applicable

The app must preserve enough source metadata for a reviewer to understand where evidence came from without exposing global document access outside the app's role and environment controls.

Document storage references should use the private bucket and object path semantics defined in `09-storage-evidence.md`. The Supabase document record, not object metadata alone, is the source of truth for environment, ownership, workflow linkage, and access control.

## Structured Output Contract

The canonical structured output must include:

```json
{
  "output_id": "<output_id>",
  "schema_version": "document_review_output_v1",
  "workflow_run_id": "<workflow_run_id>",
  "trace_id": "<trace_id>",
  "model_call_id": "<model_call_id>",
  "summary": {
    "text": "string",
    "evidence_chunk_ids": ["<chunk_id>"]
  },
  "extracted_fields": [
    {
      "field_id": "<profile_field_id>",
      "field_name": "string",
      "value": "string | number | boolean | null",
      "confidence": 0.0,
      "evidence_chunk_ids": ["<chunk_id>"],
      "notes": "string"
    }
  ],
  "findings": [
    {
      "finding_id": "<finding_id>",
      "category_id": "<profile_category_id>",
      "category": "string",
      "severity": "low | medium | high",
      "description": "string",
      "evidence_chunk_ids": ["<chunk_id>"]
    }
  ],
  "missing_items": [
    {
      "item_id": "<profile_item_id>",
      "item_name": "string",
      "description": "string",
      "required": true
    }
  ],
  "risk_flags": [
    {
      "risk_flag_id": "<risk_flag_id>",
      "risk_rule_id": "<profile_risk_rule_id>",
      "risk_type": "string",
      "severity": "low | medium | high",
      "rationale": "string",
      "evidence_chunk_ids": ["<chunk_id>"]
    }
  ],
  "recommendation": {
    "recommendation_id": "<recommendation_id>",
    "decision": "approve | approve_with_conditions | needs_review | reject",
    "rationale": "string",
    "evidence_chunk_ids": ["<chunk_id>"]
  },
  "confidence": 0.0,
  "evidence_chunk_ids": ["<chunk_id>"],
  "review_status": "pending_human_review"
}
```

Evidence must be attached at the smallest useful level. The app must not rely only on a global evidence list when a specific field, finding, risk flag, or recommendation depends on document content.

Top-level `evidence_chunk_ids` and `confidence` are workflow-level summaries; per-section evidence and confidence are authoritative for that section. When a reviewer or downstream consumer must decide based on a specific field, finding, risk flag, or recommendation, they should use the per-section values, not the top-level summary.

The app must validate structured output before storing it as a completed AI review. Invalid output must enter `validation_failed` state.

The implementation should express this contract as a real JSON Schema. Confidence values must be bounded from 0.0 to 1.0. Corrections, diffs, and evaluation examples must reference stable output IDs and per-item IDs rather than relying on array position.

## Workflow State Fields

The workflow state model must be explicit and testable. Processing, review, and evaluation marking are separate fields so marking an example never overwrites the business review decision.

Required processing states:

| `processing_state` | Meaning |
|---|---|
| `uploaded` | Accepted upload metadata exists. |
| `text_extracted` | Text extraction completed. |
| `chunked` | Chunk metadata and stable chunk IDs exist. |
| `ai_review_completed` | AI output was generated and validated. |
| `validation_failed` | AI output or evidence references failed validation. |
| `processing_failed` | Extraction, chunking, gateway, or storage failure stopped processing. |
| `archived` | Workflow is no longer active. |

Required review statuses are owned by `10-human-review-workflow.md` and include `not_required`, `pending_human_review`, `approved`, `rejected`, `correction_requested`, and `corrected`.

Required evaluation markers:

| `evaluation_marker` | Meaning |
|---|---|
| `not_marked` | Output has not been marked as an evaluation candidate. |
| `candidate` | Reviewer marked the output as an evaluation candidate. |
| `accepted_to_dataset` | Dataset owner accepted the candidate into a versioned dataset. |
| `rejected_for_dataset` | Dataset owner rejected the candidate. |

State transitions must be stored in Supabase with actor, timestamp, previous state/status/marker, next state/status/marker, environment, and workflow run ID.

## Human Review Requirements

The Streamlit review UI must allow authorized reviewers to:

- view uploaded document metadata
- view extracted structured output
- inspect source/evidence chunks
- approve output
- reject output
- request correction
- submit corrected fields/findings/recommendations
- comment on output
- mark an approved, rejected, or corrected output as an evaluation example

Human review behavior, review actions, and review output storage are governed by `10-human-review-workflow.md`. Risk-level review expectations are governed by `08-risk-security-access.md`.

## Audit Events

The app must emit audit events for important workflow and configuration actions.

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

## Evaluation Requirements

The Document Review Assistant must include a default evaluation pack. The evaluation pack must include representative documents for each sample profile.

Minimum evaluation checks:

- upload validation behavior
- profile validation behavior
- text extraction and chunk creation
- structured output schema validity
- evidence chunk ID presence
- evidence chunk ID existence
- review state transitions
- expected finding/risk flag behavior for sample documents
- MLflow trace creation
- Supabase workflow record creation
- audit event emission

Human reviewers can mark reviewed outputs as evaluation examples. The feedback-to-evaluation lifecycle is defined in `11-evaluation-feedback-loop.md`.

## Error Handling Requirements

The app must fail safely and preserve useful debugging evidence.

Required behavior:

- Upload validation errors must stop before storage when the error can be detected before file persistence.
- If a document is stored before a later processing failure, the document record must remain linked to a failed workflow state.
- Text extraction failures must not call Claude.
- Chunking failures must not call Claude.
- Claude call failures must preserve workflow run metadata, trace attempt metadata, and retry eligibility.
- Structured output validation failures must not move to human approval.
- Evidence references to missing chunks must fail validation.
- Reviewer actions must fail closed when authorization is missing or environment binding is invalid.

No failed workflow may be presented as approved, production-ready, or eligible for release.

## Sample Review Profiles

### Subscription Document Checking

Purpose: review subscription-related documents for required fields, inconsistencies, missing items, and operational risk flags.

Example extractable fields:

- subscriber or entity name
- subscription amount
- effective date
- signature status
- payment method
- required supporting documents

Example findings:

- missing signature
- inconsistent entity name
- missing payment information
- unclear effective date

### Onboarding Checklist Support

Purpose: review onboarding document packets against a required checklist and identify missing or incomplete materials.

Example extractable fields:

- applicant or entity name
- onboarding package type
- submitted document list
- missing required document list
- reviewer notes

Example findings:

- required document missing
- expired document
- unreadable or incomplete section
- mismatch between submitted documents and checklist

### Compliance-Style Review Assistance

Purpose: assist reviewers by identifying potential compliance issues and source-backed risk flags in internal document workflows.

Example extractable fields:

- policy or requirement reference
- reviewed party
- relevant date
- control or obligation mentioned
- exception or risk indicator

Example findings:

- required disclosure missing
- policy exception detected
- ambiguous obligation language
- high-risk clause or statement requiring reviewer attention

These sample profiles are implementation fixtures for the reusable core. They are not separate production apps.

## Acceptance Criteria

The Document Review Assistant is MVP-ready when:

1. A user can create a workflow run with one of the three sample profiles.
2. The app enforces the 50 MB per-file upload limit.
3. Unsupported file types are rejected before AI processing.
4. Accepted documents have file metadata and storage references stored in Supabase.
5. Extracted text is chunked and assigned stable chunk IDs.
6. Claude is called only through the approved model access route.
7. AI output validates against the structured output contract.
8. Evidence/source display uses document chunk IDs.
9. Human reviewers can approve, reject, correct, request correction, comment, and mark evaluation examples without overwriting the review decision.
10. Processing state, review status, and evaluation marker transitions are stored in Supabase.
11. AI behavior evidence is logged in MLflow.
12. Required audit events are emitted.
13. The default evaluation pack runs against all three sample profiles.
14. Validation failures and processing failures are visible to the AI Enablement team.
15. The app can run locally from the MVP Docker runtime described in `12-release-cicd-rollback.md`.

## Non-Goals

The Document Review Assistant must not expand MVP scope into:

- audio workflows
- video workflows
- image workflows
- unrestricted write-action tools
- unrestricted MCP access
- external client-facing workflows
- full enterprise document management
- full database schema design
- multi-app orchestration

See `00-platform-charter.md` for canonical MVP non-goals.

## Implementation References

- Standard AI app contract: `03-ai-app-contract.md`
- Model and tool access: `06-model-tool-access-gateway.md`
- Governance registry and audit events: `07-governance-registry.md`
- Risk, security, and access: `08-risk-security-access.md`
- Storage and evidence boundaries: `09-storage-evidence.md`
- Human review workflow: `10-human-review-workflow.md`
- Evaluation requirements: `11-evaluation-feedback-loop.md`
- Release requirements: `12-release-cicd-rollback.md`
