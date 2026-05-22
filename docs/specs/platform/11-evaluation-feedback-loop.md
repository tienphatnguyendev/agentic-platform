# Evaluation And Feedback Loop

## Purpose

This spec owns evaluation packs, quality signals, hard and soft gates, minimum datasets, and the feedback-to-evaluation loop.

## AI Quality Signals

- evaluation pass rate
- hallucination/factuality check result
- structured output validity
- source/evidence coverage
- latency
- error rate
- token/cost estimate
- model/tool trace completeness

Business value metrics live in `13-dashboard-business-value.md`.

## Requirement Levels

| Phase label | Evaluation requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The Document Review demo includes a default evaluation pack outline and sample checks for all three sample profiles. | Local evaluation run or documented sample-check result. |
| Phase 2 governed MVP | Each runnable template or hardened app has a versioned evaluation pack, small dataset, hard gates, soft gates, and MLflow evaluation run tracking. | Dataset version, evaluation run ID, gate results, and Supabase dataset metadata. |
| Production gate | Production promotion requires passing hard gates on the release dataset version and documented review of soft-gate warnings. | Release-linked evaluation run, hard-gate pass evidence, and soft-gate signoff where warnings exist. |

## Evaluation Requirements

Each runnable template or hardened app must include a default evaluation pack. Starter blueprints must include an evaluation-pack outline or fixture stub, but they do not need executable evaluation packs until hardened.

### Evaluation Pack Contents

- sample test cases
- expected output format
- schema validation checks
- source/evidence checks where applicable
- basic hallucination/factuality checks where applicable
- latency threshold
- human-review workflow check

### Evaluation Gate Policy

Hard gates:

- structured output schema validity
- required evidence chunk IDs are present where applicable
- required fields are not missing
- integration checks pass
- basic latency threshold passes

| Gate | Phase | Default threshold | Blocking behavior | Required artifact |
|---|---|---|---|---|
| Structured output schema validity | Phase 1 demo | 100% of evaluated cases validate. | Blocks release when failed. | Evaluation run ID and schema validation report. |
| Required evidence coverage | Phase 1 demo | 100% of evidence-required outputs include existing source IDs. | Blocks release when failed. | Evidence coverage report. |
| Required field presence | Phase 1 demo | 100% of required fields present or explicitly null with allowed reason. | Blocks release when failed. | Field validation report. |
| Integration checks | Phase 2 governed MVP | All configured app, gateway, Supabase, MLflow, review, and audit checks pass. | Blocks `staging_uat` and production when failed. | CI/check run and evaluation run ID. |
| Latency threshold | Phase 2 governed MVP | Meets the app contract threshold for the release dataset. | Blocks production unless release approver records an exception. | Latency report linked to release. |
| Regression tolerance | Production gate | No hard-gate regression against previous production release. | Blocks production when failed. | Prior release comparison. |

Soft gates split by source:

**Evaluation-pack soft gates** (sourced from evaluation runs):

- hallucination/factuality check result
- token/cost estimate

**Production-monitoring soft gates** (sourced from Supabase production review records and dashboard metrics defined in `13-dashboard-business-value.md`):

- approval rate
- correction rate
- reviewer feedback trends

Soft gates must have warning thresholds in the app evaluation pack (for evaluation-pack soft gates) or in the app contract (for production-monitoring soft gates). Warnings require technical-owner review before `staging_uat` and release-approver review before production. High-risk apps require risk-reviewer signoff when factuality, evidence coverage, approval rate, or correction rate warning thresholds are exceeded.

## Minimum Evaluation Dataset

Each hardened app should start with a small evaluation dataset. Phase 2 governed MVP requires at least 20 test cases for a runnable or hardened app. Production gate evaluation should use 20-50 representative cases unless the release approver and risk reviewer approve a smaller dataset for a low-risk app.

The 20-case minimum is a floor; apps should grow the dataset as they accumulate reviewed examples through the feedback loop.

The initial dataset should be curated by the business owner with support from the AI Enablement team.

Dataset metadata should be stored in Supabase. Evaluation runs and evaluation results should be tracked in MLflow.

The release record must identify the dataset version used for gate decisions. Production gate evaluation uses the release dataset version, not an ad hoc local sample.

## Feedback Loop

Human feedback should be stored in Supabase first, then linked or exported into MLflow evaluation workflows.

Human reviewers can mark reviewed outputs as evaluation examples. Those examples should preserve the original input, generated output, corrected output where applicable, evidence chunk IDs, reviewer decision, and linked workflow run.

Marked examples are candidates until accepted by the dataset owner. Candidate examples must pass redaction/sensitive-data checks from the Risk Card, dedupe checks, and dataset-owner approval before becoming part of a versioned evaluation dataset. Promotion into a dataset must generate an audit event and a new dataset version or append-only version note.

## Related Specs

- Standard app contract: `03-ai-app-contract.md`
- Storage and evidence boundaries: `09-storage-evidence.md`
- Human review workflow: `10-human-review-workflow.md`
- Release evaluation gates: `12-release-cicd-rollback.md`
- Dashboard visibility: `13-dashboard-business-value.md`
