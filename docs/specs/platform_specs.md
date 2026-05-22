# SPECS.md

# Minimum Viable Agentic Platform — Claude-First

## 1. Purpose

Build a **Minimum Viable Agentic Platform** that helps business teams convert valuable Claude-first prototypes into trusted internal AI workflows.

The platform is not designed to replace Claude as the creative prototyping space. Business users continue using Claude to explore ideas, prompts, and workflow logic. When a prototype proves valuable, the AI Enablement team uses this platform to harden it into an internal app with governance, security, human review, evaluation, auditability, and release control.

Core message:

> We are not building one AI app. We are building a repeatable hardening path for many Claude-first business prototypes.

---

## 2. Problem Statement

Business teams can now create sophisticated AI prototypes quickly using Claude. However, prototypes are not automatically safe, governable, repeatable, or production-ready.

Common gaps include:

- unmanaged model access
- unclear ownership
- prompt logic hidden inside chat history
- no structured output contract
- no human review workflow
- no audit trail
- no versioning
- no evaluation set
- no release path
- no rollback plan
- unclear data/tool permissions
- no visibility into usage, quality, latency, cost, or business value

The platform should provide a minimum viable but production-minded path from **prototype** to **trusted internal workflow**.

---

## 3. Goals

1. Support many internal AI use cases through reusable platform patterns.
2. Keep Claude as the main business prototyping space.
3. Convert approved Claude prototypes into hardened internal apps.
4. Provide reusable templates for common workflow categories.
5. Standardize model access, tool access, UI, review, evaluation, audit, and release.
6. Apply Unity Catalog-inspired governance to agentic assets.
7. Use lightweight implementation first, not a full enterprise catalog or self-service portal.
8. Provide business-value visibility, not only technical monitoring.
9. Keep the MVP simple enough to build, demo, and explain clearly.

---

## 4. Non-Goals

The MVP will not include:

- full enterprise AI platform
- full self-service platform portal
- full AI asset marketplace
- complex multi-agent orchestration
- fine-tuning
- self-hosted models
- complex A/B testing
- full visual lineage graph
- deep database schema design
- detailed internal `platform_sdk` implementation
- Kubernetes-first deployment
- external client-facing AI workflows
- unrestricted MCP tool access
- unrestricted write-action tools
- audio, video, or image workflows

---

## 5. Users

### 5.1 Primary Users

**Business builders / operations users**

They prototype workflows in Claude and provide workflow knowledge, examples, feedback, and business success criteria.

### 5.2 Platform Users

**AI Enablement team**

They review prototypes, classify risk, select templates, harden apps, configure governance, manage release quality, and operate the platform pattern.

### 5.3 Review Users

**Business reviewers / domain experts**

They validate AI outputs, approve or reject results, correct outputs, and provide feedback for evaluation improvement.

### 5.4 Governance Users

**Technical owners / risk reviewers / platform admins**

They approve releases, review access policies, manage owners, monitor audit events, and enforce governance controls.

---

## 6. High-Level Architecture

```text
Many Claude-first business prototypes
        ↓
Governed Intake Layer
        ↓
Minimum Viable Agentic Platform Core
        ↓
Agentic Governance Control Plane
        ↓
Delivery & Runtime Layer
        ↓
Business Value + Evaluation Feedback Loop
```

---

## 7. Architecture Layers

## 7.1 Governed Intake Layer

The intake layer converts a Claude prototype into a governable candidate for hardening.

### Required intake artifacts

- Prototype Spec
- AI Risk Card
- business owner
- technical owner
- use case category
- selected template
- expected input type
- expected output type
- data sensitivity level
- tool access requirement
- human review requirement
- release target
- success metrics

### Intake principles

- Lightweight but governed.
- Not just informal concierge handling.
- Not a full portal in MVP.
- Can start as a structured form, registry entry, or controlled workflow.

---

## 7.2 Minimum Viable Agentic Platform Core

The platform core provides the minimum reusable technical building blocks needed to harden Claude prototypes.

### Core components

- FastAPI backend
- Streamlit internal UI
- approved Claude-only model access
- optional governed MCP tool layer
- Supabase operational store
- MLflow tracing and evaluation layer
- reusable AI app templates
- human review workflow
- source/evidence display pattern
- audit event emission

### First workflow types

The MVP supports **text and document workflows only**.

The only fully working MVP app is the **Document Review Assistant**. The Internal Knowledge/RAG Assistant and Structured Workflow Assistant are included as starter blueprints, not fully runnable production apps in the MVP.

---

## 7.3 Agentic Governance Control Plane

The governance control plane is inspired by Databricks Unity Catalog patterns, but it is not a full Databricks implementation.

### Purpose

Govern important agentic assets as controlled objects with ownership, permissions, environment binding, lineage, audit events, and release approval.

### MVP implementation boundary

Start with:

- lightweight registry
- metadata records
- approval workflow
- policy-as-configuration
- audit events
- lineage links
- simple dashboard view

Do not start with:

- full catalog UI
- complex policy engine
- enterprise marketplace
- full visual lineage graph

---

## 7.4 Delivery & Runtime Layer

The delivery layer turns a hardened app into a controlled internal release.

### Required release stages

```text
Dev → Staging/UAT → Internal Production
```

### Runtime choice

Use Docker as the packaging and runtime standard for the MVP.

The MVP app must run from a Docker image locally and be ready for deployment to a managed container/app service. Kubernetes is not required for MVP.

### CI/CD requirements

GitHub Actions should:

- build Docker images
- run unit tests
- run integration checks
- run basic AI evaluation checks
- deploy to dev
- promote to staging/UAT
- promote to internal production after approval
- support rollback

---

## 7.5 Business Value + Evaluation Feedback Loop

The platform must measure both technical health and business value.

### Business value signals

- number of workflow runs
- human approval rate
- correction rate
- average processing time
- estimated time saved
- review throughput
- manual effort reduced
- user feedback

### AI quality signals

- evaluation pass rate
- hallucination/factuality check result
- structured output validity
- source/evidence coverage
- latency
- error rate
- token/cost estimate
- model/tool trace completeness

---

# 8. MVP Building Blocks

## 8.1 Approved Claude / Model Access

Hardened internal apps must not rely on personal Claude workspaces, personal API keys, local secrets, or shared credentials.

The platform should provide Claude-only model access through a governed access layer for MVP.

Multi-provider model routing is out of scope for MVP.

### Requirements

- central approved Claude route
- credential isolation
- no model keys in Git
- no model keys in prompts/specs
- logging of model calls
- trace ID generated for each workflow run
- cost/latency/token metadata captured where available
- model access governed separately from tool access

---

## 8.2 Reusable Templates

The MVP provides three reusable templates.

Template maturity for MVP:

- Document Review Assistant: fully working demo app and reusable template.
- Internal Knowledge / RAG Assistant: starter blueprint only.
- Structured Workflow Assistant: starter blueprint only.

### Template 1: Document Review Assistant

Primary demo template.

Use cases:

- document review
- subscription document checking
- onboarding checklist support
- compliance-style review assistance
- extracted field validation

Key capabilities:

- document upload
- structured extraction
- evidence/source display using document chunk IDs
- human review
- audit log
- evaluation set
- MLflow trace logging

MVP input constraints:

- supported content type: text and document workflows only
- maximum document upload size: 50 MB
- document files and document metadata stored in Supabase

MVP structured output contract:

- summary
- extracted fields
- findings
- missing items
- risk flags
- recommendation
- confidence
- evidence chunk IDs
- review status

### Template 2: Internal Knowledge / RAG Assistant

Starter blueprint in MVP.

Use cases:

- policy Q&A
- internal knowledge assistant
- procedure lookup
- team documentation search

Key capabilities:

- knowledge source connection
- retrieval-based answer generation
- source citation
- human feedback
- evaluation pack

### Template 3: Structured Workflow Assistant

Starter blueprint in MVP.

Use cases:

- checklist automation
- guided decision workflow
- form-to-output processing
- structured task support

Key capabilities:

- defined input contract
- structured output schema
- optional tool calls
- human review
- workflow state tracking

---

## 8.3 AI App Contract

Every hardened app must follow a standard AI app contract.

### Required contract elements

- standard input format
- structured output schema
- prompt version
- Claude-only model route
- allowed tools
- evidence/source display with document chunk IDs when applicable
- human review workflow
- audit event requirements
- evaluation checks
- owner metadata
- release status
- rollback path
- business success metrics

---

## 8.4 Streamlit Review UI

Each template should include a ready-made Streamlit review UI.

Human review is required according to risk level and use case. It is mandatory for medium-risk outputs before business use, mandatory for high-risk outputs before any production use, and optional feedback for low-risk outputs unless the app-specific Risk Card requires stricter review.

### Review actions

- approve output
- reject output
- correct output
- comment on output
- mark as evaluation example
- view source/evidence
- view workflow status

Business users should mainly interact through this UI, not through code, direct API calls, or infrastructure tools.

---

## 8.5 Supabase Operational Store

Supabase is the operational system of record for the MVP.

### Supabase stores

- workflow records
- app metadata
- owner metadata
- review status
- structured outputs
- prompt version references
- audit events
- document storage and document metadata
- dashboard data

Detailed database schema is out of scope for this specification stage and will be discussed later. The conceptual entities should still be clear enough to guide implementation: apps, workflow runs, owners, prompts, documents, document chunks, reviews, audit events, policies, risk cards, releases, and dashboard metrics.

Environment isolation should start as logical isolation in the MVP: records include an environment field, policies enforce environment boundaries, and production secrets/configuration are separate. Full physical isolation through separate projects or infrastructure can be added after the MVP.

---

## 8.6 MLflow AI Evidence Layer

MLflow is used for AI behavior evidence, not as the main business database.

### MLflow stores/tracks

- traces
- model calls
- prompt/model experiments
- evaluation runs
- latency and token/cost metadata where available
- human feedback links or exported feedback
- regression test results
- production-quality observations

### Design rule

```text
Supabase = workflow and audit source of truth
MLflow = AI behavior and evaluation evidence
```

---

## 8.7 Optional MCP Tool Layer

MCP is included as a controlled optional tool access layer.

### MCP principles

- approved tools only
- read-only tools first
- write-action tools disabled by default
- each template defines allowed tools
- human review follows the app risk/use-case policy
- tool access governed separately from model access
- tool calls generate audit events

### First approved MCP tool types

- document search
- policy lookup
- knowledge retrieval
- database lookup
- read-only business system lookup

MVP day-one MCP usage should prefer document search and policy lookup. Write tools should be avoided in the first demo unless they are mocked.

### Write-action MCP tools

Write actions require stricter approval and explicit human confirmation.

Minimum approval flow:

1. The model proposes a write action.
2. The reviewer sees the target system, action, payload, and expected effect.
3. The reviewer explicitly confirms the action.
4. The Agentic Access Gateway executes the action.
5. The platform records an audit event with actor, action, input, outcome, and linked trace ID.

Examples:

- update CRM record
- create ticket
- change workflow status
- send notification
- modify business data

---

# 9. Unity Catalog-Inspired Governance Design

The platform borrows governance ideas from Databricks Unity Catalog and Unity AI Gateway.

It does not attempt to recreate Databricks.

## 9.1 Governance Principle

Everything important in the agentic platform should become a governed asset.

## 9.2 Governed Agentic Assets

The MVP governance registry should live in Supabase and be exposed through the FastAPI/admin UI.

The governance registry should track:

- Claude prototype
- Prototype Spec
- AI Risk Card
- prompt version
- reusable template
- internal app
- approved Claude-only model route
- approved MCP tool
- document or knowledge source
- evaluation set
- MLflow trace
- human review
- release version
- access policy

## 9.3 Namespace Pattern

Borrow the three-level namespace idea and adapt it to agentic workflows.

The namespace format is a hard validation rule for governed assets:

```text
domain.workflow.asset
```

Examples:

```text
fund_ops.investor_onboarding.document_review_app
fund_ops.investor_onboarding.subscription_doc_prompt_v3
fund_ops.investor_onboarding.kyc_policy_search_tool
legal.contract_review.risk_clause_extraction_prompt_v1
hr.internal_knowledge.employee_policy_rag_app
```

## 9.4 Permission Model

Permissions should be action-based.

### MVP permissions

| Permission | Meaning |
|---|---|
| Browse | Can discover metadata |
| Use | Can run an app or approved Claude route |
| Execute Tool | Can call an approved MCP tool |
| Review | Can approve, reject, or correct AI outputs |
| Edit | Can modify spec, prompt, or workflow config |
| Approve Release | Can approve promotion to production |
| Admin | Can manage policies, owners, and access |

## 9.5 Access Decision Model

Access should not depend on user role alone.

Access decisions should consider:

```text
user + app + environment + asset + risk level
```

Example:

```text
A staging app can use a policy lookup tool with sampled UAT data,
but cannot use a production write-action CRM tool without approval.
```

## 9.6 Environment Binding

Different environments have different allowed access.

| Environment | Allowed access |
|---|---|
| Dev | mock/sample data, test prompts, low-risk tools |
| Staging/UAT | UAT data, approved reviewers, evaluation set |
| Internal Production | approved data sources, approved MCP tools, production prompt versions, named owners |

The MVP should use logical environment isolation first. Every environment-scoped record must identify its environment, and policies must prevent production assets, prompts, tools, and documents from being used by dev or staging apps unless explicitly allowed.

## 9.7 Control Plane Separation

The platform should separate three control planes:

1. Model Access Control
2. Tool Access Control
3. Data/Document Access Control

These can be implemented lightly in the MVP through registry metadata and policy-as-configuration.

## 9.8 Agentic Access Gateway

The Agentic Access Gateway enforces access to models and tools.

### Responsibilities

- route model calls
- route MCP tool calls
- isolate credentials
- generate trace IDs
- emit audit events
- enforce policy-as-configuration
- apply risk-level rules
- block unauthorized calls
- collect latency/cost/token metadata where available

## 9.9 Audit Events

Audit events are mandatory for important platform actions.

### Minimum audit event schema

Each audit event should include:

- event ID
- event type
- timestamp
- actor ID
- environment
- asset namespace
- workflow run ID where applicable
- trace ID where applicable
- risk level where applicable
- action
- outcome
- metadata

### Audit retention and access

MVP audit retention should default to one year unless internal policy requires longer retention.

Global audit access is limited to technical owners, risk reviewers, and platform admins. Business reviewers may view review history for workflows they are authorized to review, but not global platform audit logs.

### Required audit events

- app.created
- app.updated
- app.promoted_to_staging
- app.promoted_to_production
- app.rollback_triggered
- model.called
- mcp_tool.called
- document.retrieved
- output.generated
- human_review.approved
- human_review.rejected
- human_review.corrected
- prompt.version_changed
- risk_level.changed
- permission.updated
- policy.updated

## 9.10 Lineage

Lineage is a first-class MVP requirement, even if the first version uses metadata links instead of a full graph UI.

The MVP lineage implementation should use relational metadata links in Supabase, not a graph database or visual lineage graph.

The platform should track:

```text
Claude prototype
  → Prototype Spec
  → AI Risk Card
  → selected template
  → prompt version
  → approved Claude route
  → MCP tool calls
  → retrieved documents/data
  → structured output
  → human review
  → release version
  → evaluation dataset update
```

---

# 10. Governed Intake Artifacts

## 10.1 Prototype Spec

Each Claude prototype must be converted into a Prototype Spec before hardening.

### Prototype Spec fields

- prototype name
- business problem
- target users
- current Claude workflow description
- input types
- output types
- expected structured output
- source documents/data used
- prompt logic summary
- required tools
- human review requirement
- expected business value
- known risks
- success metrics

## 10.2 AI Risk Card

Each hardened app requires an AI Risk Card.

Risk level should be assigned using four factors:

- data sensitivity
- failure impact
- tool access level
- human review need

### Risk level rubric

| Risk level | Meaning | Review expectation |
|---|---|---|
| Low | Internal non-sensitive text, read-only behavior, and low consequence if output is wrong | Human feedback optional unless the app Risk Card requires review |
| Medium | Business-sensitive documents, structured outputs, or outputs used in operational decisions | Human review required before business use |
| High | Regulated or sensitive data, financial/legal/compliance impact, write actions, or production decision support | Human review and named approval required before production use |

### AI Risk Card fields

- risk level: low / medium / high
- data sensitivity
- user group
- failure impact
- tool access level
- write-action requirement
- human review requirement
- source/evidence requirement
- rollback owner
- release approver

---

# 11. Release Governance

## 11.1 Environments

The MVP uses:

```text
Dev → Staging/UAT → Internal Production
```

## 11.2 Promotion Requirements

Promotion to internal production requires:

- Prototype Spec completed
- AI Risk Card completed
- business owner assigned
- technical owner assigned
- template selected
- model access approved
- MCP tool access approved where applicable
- evaluation checks passed
- human review flow working
- SSO/RBAC configured
- audit events enabled
- rollback path defined
- production readiness checklist completed
- explicit release approver recorded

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
- release approver approval from the AI Risk Card
- risk reviewer approval for high-risk apps

## 11.3 Rollback Requirements

Production apps must support rollback of:

- app version
- container image
- prompt version
- tool-access policy version
- release configuration

MVP rollback target: restore the previous known-good production configuration within 30 minutes during business hours.

Rollback may be manual in MVP, but the runbook must identify the exact container image, prompt version, policy version, and release configuration to restore.

---

# 12. Security Requirements

## 12.1 Secrets

Secrets must stay outside the codebase.

Do not store these in Git, prompts, or specs:

- Claude API keys
- Supabase service keys
- MCP credentials
- service tokens
- document storage secrets
- CRM/API tokens

## 12.2 Authentication

Internal production apps require SSO/RBAC.

Dev and staging can use simpler access during early testing, but production must enforce proper internal access control.

SSO answers who the user is. RBAC answers what the user can do.

Production RBAC must map authenticated users to MVP permissions such as Use, Review, Edit, Approve Release, and Admin.

## 12.3 Sensitive Data Handling

The MVP should include sensitive data handling from day one.

Minimum controls:

- avoid storing unnecessary sensitive data in traces
- mask/redact sensitive fields before sending to MLflow where needed
- restrict document access by environment and user role
- keep audit logs for sensitive workflow actions
- require human review for high-risk outputs

---

# 13. Evaluation Requirements

Each template must include a default evaluation pack.

## 13.1 Evaluation Pack Contents

- sample test cases
- expected output format
- schema validation checks
- source/evidence checks where applicable
- basic hallucination/factuality checks where applicable
- latency threshold
- human-review workflow check

### Evaluation gate policy

Hard gates:

- structured output schema validity
- required evidence chunk IDs are present where applicable
- required fields are not missing
- integration checks pass
- basic latency threshold passes

Soft gates:

- hallucination/factuality check result
- approval rate
- correction rate
- token/cost estimate
- reviewer feedback trends

## 13.2 Minimum Evaluation Dataset

Each hardened app should start with a small evaluation dataset, such as 20–50 test cases.

The initial dataset should be curated by the business owner with support from the AI Enablement team.

Dataset metadata should be stored in Supabase. Evaluation runs and evaluation results should be tracked in MLflow.

## 13.3 Feedback Loop

Human feedback should be stored in Supabase first, then linked or exported into MLflow evaluation workflows.

Human reviewers can mark reviewed outputs as evaluation examples. Those examples should preserve the original input, generated output, corrected output where applicable, evidence chunk IDs, reviewer decision, and linked workflow run.

---

# 14. Dashboard Requirements

The MVP dashboard starts simple, using Supabase data and a lightweight Streamlit/admin view.

## 14.1 Business View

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
time_saved = runs_completed * baseline_manual_minutes - AI_workflow_minutes - review_minutes
```

The business owner sets the baseline manual minutes for each app.

## 14.2 Technical / Governance View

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

---

# 15. MVP Deliverables

## 15.1 Required MVP Deliverables

1. One working document-review demo app.
2. One reusable template repo.
3. Two starter template blueprints:
   - Internal Knowledge/RAG Assistant
   - Structured Workflow Assistant
4. Lightweight governance registry.
5. Simple Streamlit/admin dashboard.
6. Supabase operational store.
7. MLflow trace/evaluation layer.
8. CI/CD path using GitHub Actions.
9. Dockerized app package ready for managed container/app-service deployment.
10. Dev → Staging/UAT → Internal Production release path.
11. Production readiness checklist.
12. Future vision from MVP hardening path to enterprise agentic platform.

---

# 16. Phased Implementation Plan

## Phase 1 — Demo + Template

Objective: Prove the platform pattern with one document-review demo.

Deliverables:

- document review template
- FastAPI backend
- Streamlit review UI
- approved Claude-only model access path
- structured output schema
- source/evidence display
- human review actions
- Supabase workflow storage
- MLflow trace logging

## Phase 2 — Governance + CI/CD

Objective: Add controlled release and governance discipline.

Deliverables:

- Prototype Spec
- AI Risk Card
- lightweight registry
- policy-as-configuration
- audit events
- CI/CD pipeline
- dev/staging/internal production release flow
- production readiness checklist
- rollback support

## Phase 3 — Dashboard + Evaluation Loop

Objective: Make business value and AI quality visible.

Deliverables:

- business dashboard
- technical/governance dashboard
- evaluation pack
- small evaluation dataset
- human feedback capture
- MLflow evaluation run tracking
- feedback-to-evaluation loop

---

# 17. Acceptance Criteria

The MVP is successful when:

1. A Claude prototype can be converted into a hardened internal app using the platform pattern.
2. The app uses a reusable template rather than a one-off implementation.
3. The app has structured inputs and outputs.
4. The app includes human review.
5. The app stores workflow truth in Supabase.
6. The app logs AI behavior evidence in MLflow.
7. The app has a completed Prototype Spec and AI Risk Card.
8. The app has assigned business and technical owners.
9. The app can move through dev, staging/UAT, and internal production.
10. The app has audit events for important actions.
11. The app has basic evaluation checks before release.
12. The app can be rolled back.
13. The dashboard shows both business value and technical/governance health.
14. The platform pattern can be reused for another Claude-first prototype.
15. The document-review app enforces the 50 MB upload limit.
16. The app stores document files and document metadata in Supabase.
17. Evidence/source display uses document chunk IDs.

---

# 18. Future Vision

After the MVP proves adoption and safe reuse, the platform can evolve toward a full enterprise agentic platform.

Future capabilities may include:

- full self-service intake portal
- full governed AI asset catalog
- MCP tool marketplace
- advanced policy engine
- advanced visual lineage graph
- advanced guardrails
- A/B testing and canary releases
- deeper CI/CD quality gates
- production monitoring automation
- fine-tuning workflows
- self-hosted model governance
- multi-agent orchestration patterns
- cross-workflow reusable tool ecosystem

---

# 19. References

This specification is based on:

- Chapter 3, *AI Agent Platform Building Blocks*, especially the idea of starting with minimum viable platform capabilities, reusable project templates, model access, runtime, rapid UI, persistence, authentication, evaluation, observability, and incremental platform evolution.
- Databricks Unity Catalog governance concepts: governed/securable objects, permissions, ownership, namespace organization, lineage, and auditability.
- Databricks Unity AI Gateway and MCP governance concepts: governed model/tool access, centralized visibility, permission enforcement, and credential isolation.
- MLflow GenAI concepts: tracing, evaluation, human feedback, and production-quality evidence for GenAI apps and agents.
