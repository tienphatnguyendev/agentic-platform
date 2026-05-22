# AI App Contract

## Purpose

Every hardened app must follow a standard AI App Contract.

This contract is the implementation boundary between a Claude prototype and a governed internal AI workflow. It turns the Prototype Spec, AI Risk Card, selected template, prompt, model route, tool policy, review flow, evaluation pack, release record, and business metrics into one app-level agreement that can be reviewed, tested, released, and rolled back.

The contract must be concrete enough for the AI Enablement team, business owner, technical owner, risk reviewer, and release approver to decide whether an app is ready for `staging_uat` or internal production.

## Contract Principles

- One hardened app has one active AI App Contract per environment.
- The contract is required before `staging_uat`.
- The contract must be complete, approved, versioned, and linked to a release record before internal production.
- The contract describes app-level obligations and links to canonical specs for deeper platform rules.
- The contract must not contain secrets, model keys, service tokens, or raw credentials.
- The contract must support repeatable implementation, review, evaluation, audit, release, and rollback.

## Requirement Levels

| Phase label | Contract requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The Document Review demo implements the app contract shape for inputs, outputs, prompt/model route, evidence, review, storage, and trace links. | Demo configuration, structured output schema, Supabase workflow record, MLflow trace, and review record. |
| Phase 2 governed MVP | The AI App Contract is registered as a governed asset and reaches `Ready for UAT` before `staging_uat`. | Contract version, owner approvals, linked Prototype Spec, linked AI Risk Card, policy version, and evaluation pack reference. |
| Production gate | The AI App Contract is `Approved for Production`, versioned, immutable for the release, and linked to the release record before internal production. | Approved production contract, release record link, hard evaluation results, rollback path, and owner approvals. |

## Lifecycle

The AI App Contract sits after intake and before production release:

```text
Claude prototype
  -> Prototype Spec
  -> AI Risk Card
  -> selected template
  -> AI App Contract
  -> staging_uat release
  -> internal production release
  -> monitored operation
```

### Contract Status

The AI App Contract follows the canonical Governed Asset Lifecycle in `07-governance-registry.md`. AI App Contracts use these states: `draft`, `ready_for_uat`, `approved_for_production`, `deprecated`, `retired`. They do not use `superseded`; a superseding contract creates a new version of the same governed asset.

Contract-specific transition rules:

- A contract cannot move to `approved_for_production` until owners, reviewers, evaluation gates, access policies, and release approval are complete.
- Emergency rollback may restore a previously `approved_for_production` contract only through the release and rollback process in `12-release-cicd-rollback.md`.

## Required Contract Elements

Each hardened app contract must define the following elements.

### 1. App Identity

Required fields:

- app name
- governed namespace using `domain.workflow.asset`
- contract version
- app description
- selected template
- environment
- contract status
- release status
- linked release record where applicable
- business owner
- technical owner
- release approver
- risk reviewer where required
- linked Prototype Spec
- linked AI Risk Card

The namespace must follow the governance namespace rule in `07-governance-registry.md`.

### 2. Input Contract

Required fields:

- supported input types
- accepted file or payload formats
- validation rules
- size limits
- required metadata
- data sensitivity level
- source document or data requirements
- rejected input conditions

The input contract must be strict enough that invalid work is rejected before model or tool calls where practical.

For the MVP, supported app workflows are text and document workflows only. The Document Review Assistant must enforce the 50 MB document upload limit defined in `04-document-review-assistant.md`.

### 3. Structured Output Schema

Required fields:

- structured output schema name and version
- required output fields
- optional output fields
- confidence fields where applicable
- evidence/source fields where applicable
- review status field
- invalid-output handling behavior

Every hardened app must produce structured output. Free-form text can appear inside structured fields, but the app must not rely on an unstructured chat transcript as its business output.

When source evidence is applicable, outputs must include document chunk IDs, knowledge source IDs, or equivalent source references.

### 4. Prompt Version

Required fields:

- prompt namespace
- prompt version
- prompt owner
- prompt change summary
- approved environment
- linked evaluation results

Prompt versions must be governed assets. Production apps must use an approved prompt version, not prompt text copied from an unmanaged Claude chat history.

Prompt versions follow the canonical Governed Asset Lifecycle in `07-governance-registry.md`. Prompt versions use these states: `draft`, `ready_for_uat`, `approved_for_production`, `superseded`, `retired`.

Prompt version changes must generate audit events and must be compatible with the app output schema.

### 5. Claude-Only Model Route

Required fields:

- approved Claude route
- model access policy
- expected latency threshold
- trace ID requirement
- model call logging requirement
- token, cost, and latency capture where available

The MVP uses Claude-only governed model access. Hardened apps must not use personal Claude workspaces, personal API keys, shared credentials, or local secrets.

Canonical model access rules live in `06-model-tool-access-gateway.md`.

### 6. Allowed Tool Policy

Required fields:

- allowed MCP tools
- denied tools or tool classes
- tool permissions by environment
- read-only versus write-action classification
- tool audit requirements
- tool fallback behavior

Tool access must be governed separately from model access. Apps should prefer read-only tools in the MVP. Write-action tools are disabled by default and require the explicit confirmation flow defined in `06-model-tool-access-gateway.md`.

### 7. Evidence And Source Display

Required fields:

- evidence requirement
- source display pattern
- document chunk ID requirement where applicable
- source retrieval audit event requirement
- evidence storage location

Apps that use documents, policies, or knowledge sources must show supporting evidence to reviewers and preserve evidence links in workflow records.

Source-of-truth declarations for processing state, review status, and evaluation marker live in Section 11 (Storage And Evidence Boundary).

For document workflows, evidence/source display must use document chunk IDs.

### 8. Human Review Workflow

Required fields:

- review requirement
- reviewer role or group
- allowed review actions
- approval condition
- rejection condition
- correction capture
- evaluation-example marking behavior

Human review requirements are determined by app risk level and use case. Medium-risk outputs require human review before business use. High-risk outputs require human review and named approval before production use.

Reviewer workflow behavior lives in `10-human-review-workflow.md`. Risk-level review expectations live in `08-risk-security-access.md`.

For medium-risk and high-risk workflows, the app contract must specify which output states are view-only and which are business-consumable. Business use, export, downstream handoff, and write-action execution are blocked until the required review status is approved and named approval is captured where required.

### 9. Audit Event Requirements

Required fields:

- required audit event types
- workflow run ID linkage
- trace ID linkage where applicable
- actor ID requirement
- environment requirement
- asset namespace requirement
- retention expectation

Apps must emit audit events for important lifecycle, model, tool, output, review, prompt, risk, permission, policy, release, and rollback actions.

Canonical audit event schema and required event types live in `07-governance-registry.md`.

### 10. Evaluation Checks

Required fields:

- evaluation pack name and version
- minimum evaluation dataset
- hard gates
- soft gates
- evaluation result storage
- human-feedback-to-evaluation behavior

Every hardened app must include a default evaluation pack. Production promotion requires hard evaluation gates to pass.

Canonical evaluation requirements live in `11-evaluation-feedback-loop.md`.

### 11. Storage And Evidence Boundary

Required fields:

- Supabase records used by the app
- MLflow traces and evaluation records used by the app
- environment field behavior
- sensitive data redaction requirement
- source of truth for review status
- source of truth for processing state and evaluation marker

Supabase is the workflow and audit source of truth. MLflow is the AI behavior and evaluation evidence layer.

Canonical storage boundaries live in `09-storage-evidence.md`.

### 12. Owner Metadata

Required fields:

- business owner
- technical owner
- prompt owner
- risk owner or risk reviewer where required
- rollback owner
- release approver
- support contact or escalation path

Named owners are required before production promotion.

### 13. Release Status

Required fields:

- current environment
- release version
- container image reference
- prompt version
- policy version
- evaluation status
- production readiness checklist status
- approval record

Production promotion requires completed automated gates and manual approvals.

Canonical release requirements live in `12-release-cicd-rollback.md`.

### 14. Rollback Path

Required fields:

- previous known-good app version
- previous known-good container image
- previous known-good prompt version
- previous known-good tool-access policy version
- previous known-good release configuration
- rollback owner
- rollback runbook location
- rollback time target

Production apps must be restorable to the previous known-good production configuration within 30 minutes during business hours.

### 15. Business Success Metrics

Required fields:

- primary business success metric
- baseline manual minutes
- expected workflow volume
- time saved calculation inputs
- approval, rejection, and correction rate tracking
- reviewer feedback capture

Business value metrics must be visible in the dashboard.

Canonical business-value requirements live in `13-dashboard-business-value.md`.

## Contract Completeness Rules

An app is contract-complete for `staging_uat` when:

- app identity and owners are assigned
- Prototype Spec is linked
- AI Risk Card is linked
- selected template is identified
- input and output contracts are defined
- prompt version is identified
- Claude model route is approved for `staging_uat`
- allowed tool policy is defined
- human review behavior is implemented or explicitly not required by risk level
- audit events are enabled for key workflow actions
- evaluation pack exists
- release status is tracked

An app is contract-complete for internal production when:

- `staging_uat` completeness is satisfied
- contract status is `Approved for Production`
- contract version is immutable for the release
- contract is linked to the production release record
- AI Risk Card is approved for production
- business owner, technical owner, rollback owner, and release approver are named
- production prompt version is approved
- production model route is approved
- production MCP tool access is approved where applicable
- SSO/RBAC is configured
- hard evaluation gates pass
- human review flow is working where required
- audit events are enabled
- production readiness checklist is complete
- rollback path is documented
- business success metrics are configured
- explicit release approval is recorded

## AI App Contract Template

Use this template for each hardened app.

```yaml
app_identity:
  app_name:
  namespace:
  contract_version:
  description:
  selected_template:
  environment:
  contract_status:
  release_status:
  release_record:
  prototype_spec:
  ai_risk_card:

owners:
  business_owner:
  technical_owner:
  prompt_owner:
  rollback_owner:
  release_approver:
  risk_reviewer:
  support_contact:

input_contract:
  supported_input_types:
  accepted_formats:
  validation_rules:
  size_limits:
  required_metadata:
  data_sensitivity_level:
  source_requirements:
  rejected_input_conditions:

output_contract:
  schema_name:
  schema_version:
  required_fields:
  optional_fields:
  confidence_fields:
  evidence_fields:
  review_status_field:
  invalid_output_handling:

prompt_and_model:
  prompt_namespace:
  prompt_version:
  prompt_change_summary:
  approved_environment:
  linked_evaluation_results:
  approved_claude_route:
  model_access_policy:
  latency_threshold:
  trace_id_required: true
  model_call_logging_required: true

tool_policy:
  allowed_mcp_tools:
  denied_tool_classes:
  environment_permissions:
  write_action_required: false
  write_action_confirmation_flow:
  tool_audit_events_required: true
  fallback_behavior:

evidence_and_storage:
  evidence_required:
  source_display_pattern:
  document_chunk_ids_required:
  source_retrieval_audit_event_required:
  supabase_records:
  mlflow_records:
  review_status_source_of_truth: supabase
  processing_state_source_of_truth: supabase
  evaluation_marker_source_of_truth: supabase
  sensitive_data_redaction:

human_review:
  review_required:
  reviewer_roles:
  allowed_review_actions:
  approval_condition:
  rejection_condition:
  correction_capture:
  mark_as_evaluation_example_enabled:

audit:
  required_event_types:
  workflow_run_id_required: true
  trace_id_required:
  actor_id_required: true
  environment_required: true
  app_namespace_required: true
  asset_namespace_required: true
  policy_version_required:
  retention_expectation:

evaluation:
  evaluation_pack:
  evaluation_pack_version:
  minimum_dataset:
  hard_gates:
  soft_gates:
  result_storage:
  feedback_loop:

release:
  release_version:
  container_image:
  prompt_version:
  policy_version:
  evaluation_status:
  production_readiness_checklist:
  approval_record:

rollback:
  previous_known_good_app_version:
  previous_known_good_container_image:
  previous_known_good_prompt_version:
  previous_known_good_policy_version:
  previous_known_good_release_config:
  rollback_owner:
  rollback_runbook:
  rollback_time_target:

business_metrics:
  primary_success_metric:
  baseline_manual_minutes:
  expected_workflow_volume:
  time_saved_formula_inputs:
  approval_rate_tracking:
  rejection_rate_tracking:
  correction_rate_tracking:
  reviewer_feedback_capture:
```

## Canonical References

Use these specs for detailed requirements:

- Prototype intake fields: `02-intake-contract.md`
- Runnable MVP Document Review Assistant: `04-document-review-assistant.md`
- Starter-only template blueprints: `05-template-blueprints.md`
- Model route and tool access: `06-model-tool-access-gateway.md`
- Governed assets and audit events: `07-governance-registry.md`
- Risk, security, and access rules: `08-risk-security-access.md`
- Supabase and MLflow storage boundaries: `09-storage-evidence.md`
- Human review workflow: `10-human-review-workflow.md`
- Evaluation checks: `11-evaluation-feedback-loop.md`
- Release status and rollback path: `12-release-cicd-rollback.md`
- Business success metrics: `13-dashboard-business-value.md`
