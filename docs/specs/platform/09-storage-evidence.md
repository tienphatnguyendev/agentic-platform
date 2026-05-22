# Storage And Evidence

## Purpose

This spec owns the storage responsibility boundary between Supabase and MLflow.

## Requirement Levels

| Phase label | Storage/evidence requirement | Required evidence |
|---|---|---|
| Phase 1 demo | Document Review stores workflow truth, document metadata, chunk metadata, review status, and audit events in Supabase; MLflow stores model/trace metadata. | Supabase records and MLflow trace links for a sample run. |
| Phase 2 governed MVP | Referenced payloads, documents, chunks, and tool results are authorized by app, actor, environment, action, risk level, and policy version before use. | Policy-linked records, access decision audit events, and environment-scoped references. |
| Production gate | Sensitive records, documents, traces, exports, backups, and evaluation examples follow retention, deletion/anonymization, and legal-hold rules. | Retention matrix approval, Risk Card data controls, and release readiness evidence. |

## Supabase Operational Store

Supabase is the operational system of record for the MVP.

### Supabase Stores

- workflow records
- app metadata
- owner metadata
- workflow state transitions
- review status
- review records
- structured outputs
- output evidence links
- prompt version references
- model call metadata and trace references
- audit events
- document storage and document metadata
- document chunk metadata
- evaluation candidate markers
- dashboard data

Physical migrations and exact column names are implementation details, but the MVP storage pattern is canonical:

```text
normalized core tables + JSON snapshots
```

Normalize data the platform must query, join, filter, authorize, report on, or audit. Store versioned, app-specific, or evolving contract payloads as JSON snapshots with schema version, hash, and owner metadata where applicable.

Environment isolation should start as logical isolation in the MVP: records include an environment field, policies enforce environment boundaries, and production secrets/configuration are separate. Full physical isolation through separate projects or infrastructure can be added after the MVP.

### Phase 1 Database Shape

The Phase 1 Document Review demo should use a normalized Supabase core with these conceptual tables. Implementations may adjust names, but must preserve the responsibilities and links.

| Conceptual table | Responsibility |
|---|---|
| `apps` | App identity, namespace, owner references, active environments, and baseline dashboard settings. |
| `review_profiles` | Versioned profile identity, active flag, allowed environments, reviewer group, output schema version, config hash, and profile config snapshot. |
| `workflow_runs` | Current workflow truth: app/profile/prompt versions, environment, uploader, owner metadata, risk level, policy version, processing state, review status, evaluation marker, trace ID, and failure summary. |
| `documents` | Uploaded file metadata, storage reference, content type, size, hash, uploader, extraction status, chunking status, environment, and workflow run link. |
| `document_chunks` | Stable chunk IDs, document/run links, chunk order, page/section/span metadata, extracted text or redacted preview where allowed, text hash, and storage reference where applicable. |
| `model_calls` | Gateway call record, prompt/model route refs, decision outcome, provider request metadata where available, latency/token/cost metadata, trace ID, MLflow trace URI, and redacted request/response metadata snapshots. |
| `ai_outputs` | Structured output identity, schema version, workflow run link, model call link, validation status, output JSON snapshot, validation errors, and review status pointer. |
| `output_evidence_links` | Evidence links from output sections or item IDs to document chunk IDs, preserving field/finding/risk/recommendation-level support. |
| `review_records` | Reviewer actions, comments, decisions, previous/next review states, corrected output reference, concurrency token, trace ID, and linked audit event IDs. |
| `corrected_outputs` | Reviewer-supplied output snapshots linked to the original generated output and changed fields or sections. |
| `evaluation_candidates` | Evaluation-example marking state, dataset-owner decision metadata, redaction check result, and source workflow/review/output links. |
| `workflow_state_transitions` | Append-only processing, review, and evaluation-marker transitions with actor, timestamp, previous value, next value, environment, and workflow run ID. |
| `audit_events` | Canonical audit event stream using the schema in `07-governance-registry.md`. |

The current state fields on `workflow_runs` are for efficient queues, dashboard queries, and workflow recovery. The transition and audit tables preserve reconstruction history.

### JSON Snapshot Rule

Use typed columns for values the platform enforces or reports on, including app namespace, environment, workflow run ID, trace ID, profile version, prompt version, processing state, review status, evaluation marker, risk level, policy version, actor IDs, storage references, hashes, timestamps, and audit event type.

Use JSON or JSONB snapshots for payloads whose shape can vary by app, profile, risk policy, or output schema, including:

- profile configuration snapshots
- policy and risk snapshots captured at workflow creation
- redacted model request and response metadata
- structured AI output payloads
- validation error details
- corrected output payloads
- redacted audit metadata
- future AI App Contract or Risk Card snapshots

FastAPI owns full JSON Schema validation for profile configs, model-call payloads, structured outputs, and corrected outputs. Supabase should enforce identifiers, foreign-key relationships where practical, enum-like state values, timestamps, hashes, required JSON presence, and uniqueness constraints needed for idempotency.

### Core Query Requirements

The normalized core must support these MVP queries without parsing arbitrary JSON payloads:

- reviewer queue filtered by app, environment, status, risk level, reviewer group, and age
- workflow detail lookup by workflow run ID, app namespace, environment, and trace ID
- document and chunk evidence lookup by stable chunk ID
- dashboard counts, approval/rejection/correction rates, processing time, trace coverage, and error rate
- audit lookup by app, asset namespace, workflow run ID, trace ID, actor, event type, environment, and time window
- failed-run recovery by processing state, failure code, and retry eligibility

### Phase 1 Validation Scenarios

The Phase 1 storage design is acceptable when the Document Review demo can prove these behaviors from Supabase records:

- unknown or inactive profiles, unsupported file types, missing required metadata, and files over 50 MB fail before AI processing
- accepted uploads create workflow, document metadata, storage reference, state transition, and audit records
- extraction and chunking failures do not call Claude and leave visible failed workflow state
- document chunks receive stable chunk IDs that structured outputs can reference as evidence
- structured output validation fails when required fields are invalid, confidence values are out of range, or evidence chunk IDs do not exist
- review actions preserve the previous and next state, reviewer identity, decision reason where required, concurrency token, and audit event links
- evaluation marking changes `evaluation_marker` without changing the business `review_status`
- dashboard metrics can be computed from typed Supabase fields for workflow count, review rates, processing time, trace coverage, and error rate
- secrets and document binaries do not appear in audit metadata, MLflow metadata, dashboard metrics, or client-visible configuration

### Document Storage Semantics

For the MVP, "document files stored in Supabase" means the platform uses Supabase-managed storage or Supabase records that point to an approved object store. Supabase remains the source of truth for document metadata, storage reference, ownership, environment, workflow run, extraction status, and chunk metadata.

Document binaries should not be duplicated into workflow records, audit events, MLflow traces, or dashboard metrics. Records should store references, hashes, redacted previews, or chunk IDs where possible.

Phase 1 should use private storage with type-separated buckets and environment/app/run path prefixes:

| Bucket | Contents |
|---|---|
| `workflow-documents` | Original uploaded documents and extracted or normalized document artifacts. |
| `workflow-artifacts` | Redacted model inputs, validation reports, generated artifacts, and future evaluation export artifacts. |

Recommended object path shape:

```text
{environment}/{app_namespace}/{workflow_run_id}/documents/{document_id}/{object_name}
{environment}/{app_namespace}/{workflow_run_id}/artifacts/{artifact_type}/{artifact_id}
```

The database record is authoritative for access control, ownership, environment, content type, file size, hashes, extraction state, chunking state, and workflow linkage. Object metadata is advisory and must not be the only source of authorization truth.

### Referenced Payload Authorization

Before a model call, tool call, review action, export, or dashboard drilldown uses a referenced payload, document, chunk, knowledge source, or tool result, the platform must verify:

```text
actor + app + environment + source asset + action + risk level + policy version
```

Authorization must fail closed when the reference belongs to another app or environment, when the actor lacks permission, when the policy version is missing, or when the Risk Card forbids the access. Successful source retrieval and denied source retrieval must be auditable using the canonical event catalog in `07-governance-registry.md`.

## MLflow AI Evidence Layer

MLflow is used for AI behavior evidence, not as the main business database.

### MLflow Stores / Tracks

- traces
- model calls
- prompt/model experiments
- evaluation runs
- latency and token/cost metadata where available
- human feedback links or exported feedback
- regression test results
- production-quality observations

MLflow should store links, metadata, redacted payload excerpts, evaluation metrics, and trace references. It must not become the source of truth for workflow state, review status, document access, or audit events.

### Direct-Write Redaction

Apps and templates that write directly to MLflow trace metadata, dashboard metrics, or evaluation exports must apply the Risk-Card-declared sensitive data declaration before writing. Direct writes are allowed but must use the same redaction utility as the gateway path; see `06-model-tool-access-gateway.md` and the Sensitive Data Declaration section in `08-risk-security-access.md`.

Supabase records should store MLflow links, trace IDs, evaluation run IDs, and redacted summary metadata needed for workflow reconstruction and dashboard visibility. MLflow must not be required to determine the current workflow state, review status, evaluation marker, document authorization, or audit outcome.

### Deletion And Data-Subject Rights

Deletion and data-subject-rights handling are out of scope for the MVP and are deferred to a future spec. Apps must still respect Risk-Card retention rules. The platform must not hard-code assumptions that prevent future implementation of deletion or anonymization.

## Retention Matrix

| Artifact | Phase 1 demo default | Phase 2 governed MVP default | Production gate requirement |
|---|---|---|---|
| Workflow records | Retain for demo review period. | Retain for at least audit retention unless internal policy requires longer. | Retention approved in the Risk Card and release record. |
| Document binaries or storage references | Retain only as long as needed for review/evaluation fixtures. | Retain by environment and data sensitivity; production data must not be copied into lower environments unless policy allows. | Retention, deletion/anonymization, backup retention, and legal hold rules documented. |
| Document chunks and evidence links | Retain with workflow record when needed to reconstruct review decisions. | Retain as source references; avoid duplicating full sensitive text in every record. | Retention aligned to document sensitivity and audit needs. |
| MLflow traces and evaluation results | Retain trace metadata and redacted examples for demo evidence. | Retain evaluation runs and trace links by app, environment, dataset version, and release. | Sensitive payload handling approved by Risk Card before production release. |
| Audit events | Default one year unless internal policy requires longer. | Same as canonical audit policy in `07-governance-registry.md`. | Retention and access scope approved for production. |
| Evaluation exports | Use sample or redacted fixtures where possible. | Candidate examples require review, redaction checks, and dataset-owner approval. | Export rules must respect Risk Card controls and legal hold requirements. |

## Design Rule

```text
Supabase = workflow and audit source of truth
MLflow = AI behavior and evaluation evidence
```

## Related Specs

- Governed registry, audit schema, and lineage: `07-governance-registry.md`
- Document storage requirements for the MVP app: `04-document-review-assistant.md`
- Model and tool trace requirements: `06-model-tool-access-gateway.md`
- Sensitive data controls and redaction declarations: `08-risk-security-access.md`
- Review workflow source-of-truth requirements: `10-human-review-workflow.md`
- Evaluation datasets and result tracking: `11-evaluation-feedback-loop.md`
- Dashboard data requirements: `13-dashboard-business-value.md`
