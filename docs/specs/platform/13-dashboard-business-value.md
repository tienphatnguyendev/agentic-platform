# Dashboard And Business Value

## Purpose

This spec owns business-value signals, dashboard views, and the simple MVP value formula.

## Business Value Signals

- number of workflow runs
- human approval rate
- correction rate
- average processing time
- estimated time saved
- review throughput
- manual effort reduced
- user feedback

AI quality signals live in `11-evaluation-feedback-loop.md`.

## Requirement Levels

| Phase label | Dashboard requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The demo can show workflow count, review status, processing time, and trace/audit links for sample runs. | Streamlit/admin view or fixture output from Supabase data. |
| Phase 2 governed MVP | Business, technical, governance, and evaluation metrics use defined sources, owners, time windows, and freshness expectations. | Metric dictionary and dashboard query/source mapping. |
| Production gate | Production dashboard shows business value and production health from approved release, policy, audit, evaluation, and rollback records. | Production dashboard view linked to release record and metric definitions. |

## Dashboard Requirements

The MVP dashboard starts simple, using Supabase data and a lightweight Streamlit/admin view.

Dashboard queries should use the normalized Supabase core defined in `09-storage-evidence.md`. Metrics must come from typed workflow, review, state-transition, model-call, audit, and owner/profile fields where possible. App-specific JSON snapshots may support drilldowns, but core dashboard metrics must not depend on parsing arbitrary structured-output JSON.

## Business View

Shows:

- app name
- owner
- number of runs
- approval rate
- rejection rate
- correction rate
- average processing time
- estimated time saved
- business success metric

Estimated time saved should use a simple MVP formula:

```text
time_saved = sum_over_completed_runs(baseline_manual_minutes) - aggregate_AI_workflow_minutes - aggregate_review_minutes
```

Baseline manual minutes are configured per app, optionally per profile when the app has multiple workflow variants (for example, the three Document Review profiles defined in `04-document-review-assistant.md`). The dashboard uses the most specific baseline available: per-profile if configured, otherwise per-app. The formula is aggregate over the selected dashboard time window; it is not a per-run value unless the dashboard explicitly labels it as per-run.

## Metric Dictionary

| Metric | Definition | Source | Owner | Default window | Freshness |
|---|---|---|---|---|---|
| Workflow runs | Count of workflow runs created in the selected environment. | Supabase workflow records | Technical owner | 7, 30, or 90 days | Daily for MVP |
| Approval rate | Approved reviews divided by completed reviews. | Supabase review records | Business owner | 30 days | Daily for MVP |
| Rejection rate | Rejected reviews divided by completed reviews. | Supabase review records | Business owner | 30 days | Daily for MVP |
| Correction rate | Corrected or correction-requested reviews divided by completed reviews. | Supabase review records | Business owner | 30 days | Daily for MVP |
| Average processing time | Average time from accepted upload to generated output or terminal failure. | Supabase workflow state transitions | Technical owner | 30 days | Daily for MVP |
| Estimated time saved | Aggregate baseline manual minutes minus aggregate AI workflow minutes and review minutes for completed runs. | Supabase workflow and review timestamps plus owner baseline | Business owner | 30 days | Daily for MVP |
| Trace coverage | Workflow runs with MLflow trace link divided by AI-processed workflow runs. | Supabase records and MLflow links | Technical owner | 30 days | Daily for MVP |
| Error rate | Failed workflow runs divided by started workflow runs. | Supabase workflow states | Technical owner | 30 days | Daily for MVP |
| Audit coverage | Required audit events emitted for release-critical actions, divided by required audit events expected for the same actions. Value in [0.0, 1.0]; production requires 1.0. | Supabase audit events | Platform admin | Release window | Per release |

## Technical / Governance View

Shows:

- environment
- release status
- risk level
- Claude route
- allowed MCP tools
- evaluation status
- recent audit events
- trace coverage
- error rate
- rollback version

## Related Specs

- Governance registry and audit events: `07-governance-registry.md`
- Storage source of truth: `09-storage-evidence.md`
- Evaluation status: `11-evaluation-feedback-loop.md`
- Release and rollback status: `12-release-cicd-rollback.md`
