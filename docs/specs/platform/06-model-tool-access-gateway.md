# Model And Tool Access Gateway

## Purpose

This spec owns the implementation contract for governed Claude model access, optional MCP tool access, and the MVP Agentic Access Gateway.

The gateway is the runtime enforcement point between hardened internal AI apps and external model or tool systems. It must prevent each app from inventing its own model credentials, tool credentials, access checks, trace IDs, and audit behavior.

For MVP, the gateway should be implemented as a well-bounded service/module inside the FastAPI backend. It does not need to be a separately deployed network service. The boundary must still be clear enough that it can become a standalone gateway later without changing app-level contracts.

## MVP Boundary

### In Scope

- Claude-only model routing.
- Optional governed MCP tool routing.
- Model and tool access policy checks.
- Credential isolation for Claude and MCP tools.
- Workflow run and trace ID propagation.
- Audit event emission for model calls, tool calls, policy denials, and write-action confirmations.
- Latency, token, cost, and status metadata capture where available.
- Environment-aware access enforcement for `dev`, `staging_uat`, and `internal_production`.
- Fail-closed behavior for production access decisions.

### Out Of Scope

- Multi-provider model routing.
- Self-hosted model gateway.
- Full enterprise policy engine.
- Standalone gateway deployment requirement.
- Tool marketplace.
- Unrestricted MCP tool access.
- Unrestricted write-action tools.
- End-user personal API keys.
- Local developer secrets as a production path.

## Requirement Levels

| Phase label | Gateway requirement | Required evidence |
|---|---|---|
| Phase 1 demo | Document Review model calls route through the gateway boundary and emit workflow run ID, trace ID, model audit event, and MLflow trace metadata. | Sample run showing no direct provider SDK or personal-key path. |
| Phase 2 governed MVP | Model, tool, data/document, and review policies are evaluated from governed assets and policy versions before `staging_uat` use. | Policy decision records, denied-call audit events, and approved `staging_uat` policy version. |
| Production gate | Production requests fail closed when identity, environment, risk, permissions, policy, credentials, or required review state cannot be verified from trusted sources. | Production policy version, SSO/RBAC evidence, audit coverage, and release gate evidence. |

## Runtime Placement

The MVP Agentic Access Gateway should live behind the FastAPI backend API.

```text
Streamlit / internal app UI
  -> FastAPI app endpoint
  -> workflow run creation
  -> Agentic Access Gateway
      -> model access control
      -> tool access control
      -> data/document access control handoff where applicable
  -> Claude or approved MCP tool
  -> Supabase audit/workflow records
  -> MLflow traces/evidence
```

Apps and templates call the gateway contract, not provider SDKs directly.

The Document Review Assistant may be the only fully runnable MVP app, but it must use this gateway path so future templates inherit the same control pattern.

## Approved Claude Model Access

Hardened internal apps must not rely on personal Claude workspaces, personal API keys, local secrets, shared credentials, or credentials embedded in prompts/specs.

The platform should provide Claude-only model access through the gateway for MVP.

### Requirements

- Provide a central approved Claude route.
- Isolate Claude credentials from app code, prompts, specs, and user sessions.
- Keep model keys out of Git.
- Keep model keys out of prompts and generated artifacts.
- Require a governed model route asset from the registry.
- Generate or receive a workflow run ID for each app execution.
- Generate or receive a trace ID for each workflow run.
- Log every model call as an audit event.
- Capture model name, route namespace, prompt version, latency, status, token counts, and cost metadata where available.
- Link model behavior evidence to MLflow.
- Govern model access separately from tool access.

### Model Route Inputs

A model call request to the gateway should include:

- authenticated actor context from the backend/session
- app namespace
- trusted environment derived from deployment or policy context
- workflow run ID
- trace ID
- prompt version namespace
- model route namespace
- risk level derived from the AI Risk Card and policy metadata
- input payload or payload reference
- requested output schema where applicable
- evidence/document references where applicable

The gateway should add internal metadata such as request timestamp, policy version, provider request ID where available, and execution status.

The gateway must not trust caller-supplied actor ID, environment, risk level, or policy version as authoritative. If a request carries asserted values for observability or compatibility, the gateway must compare them with trusted values and deny or flag mismatches according to policy.

### Trusted Environment Derivation

The gateway derives the trusted environment value from the deployment manifest or signed runtime configuration, not from request headers or caller-supplied fields. Implementations may use a deployment-time environment variable, a mounted configuration file, or an equivalent trusted source. If the trusted environment cannot be determined, requests must fail closed.

### Model Route Policy Checks

Before calling Claude, the gateway must verify:

- the app is registered and active for the requested environment
- the actor has `Use App` permission for the app
- the app or actor has an approved `Use Model Route` entitlement for the model route
- the model route is approved for the app, environment, and risk level
- the prompt version is approved for the environment
- the release status allows execution in the requested environment
- required human review policy exists for medium-risk and high-risk workflows
- no prohibited credential or secret values are present in model inputs

For production, missing policy data must deny the call. For `dev` and `staging_uat`, missing policy data may be allowed only when an explicit lower-environment policy permits it.

## Optional MCP Tool Layer

MCP is included as a controlled optional tool access layer.

The MVP should treat MCP tools as governed assets. Apps and templates declare the tool namespaces they are allowed to request. The gateway enforces those declarations at runtime.

### MCP Principles

- Approved tools only.
- Read-only tools first.
- Write-action tools disabled by default.
- Each runnable template or hardened app defines allowed tools.
- Tool access is governed separately from model access.
- Human review follows the app risk/use-case policy.
- Tool calls generate audit events.
- Tool outputs are linked to workflow runs and traces.
- Tool credentials are isolated from app code and model prompts.

### First Approved MCP Tool Types

- document search
- policy lookup
- knowledge retrieval
- database lookup
- read-only business system lookup

MVP day-one MCP usage should prefer document search and policy lookup. Write tools should be avoided in the first demo unless they are mocked.

### Tool Call Inputs

A tool call request to the gateway should include:

- authenticated actor context from the backend/session
- app namespace
- trusted environment derived from deployment or policy context
- workflow run ID
- trace ID
- tool namespace
- tool action
- read/write classification derived from tool registry metadata
- risk level derived from the AI Risk Card and policy metadata
- input payload or payload reference
- model-generated rationale where applicable
- expected effect for write actions

The gateway should add internal metadata such as policy version, tool version, execution status, latency, and output reference.

The gateway must classify read-only versus write-action behavior from governed tool metadata and the requested action. Caller-provided classification may be logged for debugging but must not control enforcement.

### Tool Access Policy Checks

Before executing an MCP tool call, the gateway must verify:

- the tool is registered as an approved MCP tool
- the tool namespace follows the `domain.workflow.asset` pattern
- the actor has `Execute Tool` permission for the requested app, tool, action, environment, and policy version
- the app is allowed to use the tool in the requested environment
- the tool is allowed for the app risk level
- the requested action is within the tool's approved action set
- the data/document scope is allowed for the actor, app, and environment
- write actions have explicit approval policy and reviewer confirmation

The gateway must deny any tool call that is not explicitly allowed.

### MCP Threat Controls

Approved MCP tools must still be constrained as possible injection and exfiltration paths.

Minimum controls:

- allowlisted servers, tool namespaces, and actions
- schema validation for tool inputs and outputs
- output sanitization or classification before model reuse
- scoped credentials by environment and tool
- network egress limits where practical
- response size limits and timeouts
- audit events for denied calls, successful calls, and stored result references

## Write-Action MCP Tools

Write actions require stricter approval and explicit human confirmation.

Examples:

- update CRM record
- create ticket
- change workflow status
- send notification
- modify business data

### Minimum Approval Flow

1. The model proposes a write action.
2. The gateway classifies the action as a write action.
3. The gateway verifies that the app, actor, environment, risk level, and tool policy allow write-action proposals.
4. The reviewer sees the target system, action, payload, expected effect, risk level, app namespace, tool namespace, and linked trace ID.
5. The reviewer explicitly confirms or rejects the action.
6. The gateway executes only confirmed actions.
7. The platform records an audit event with actor, reviewer, action, input reference, outcome, workflow run ID, and trace ID.

Write-action confirmation should happen through the governed human review workflow, not through free-form model conversation.

### Write-Action Requirements

- Write tools are disabled by default.
- Production write tools require named approval in the AI Risk Card.
- High-risk write actions require human review and named approval before production use.
- The reviewer must see the payload before execution.
- The reviewer decision must be stored in Supabase.
- The execution audit event must link to the reviewer decision.
- The model must not directly execute production writes.

## Access Decision Model

Gateway access decisions should consider:

```text
actor + app + environment + asset + action + risk level + policy version
```

Assets include:

- approved Claude-only model route
- approved MCP tool
- prompt version
- document or knowledge source
- internal app
- access policy

The gateway should return one of four decision outcomes:

| Outcome | Meaning |
|---|---|
| allow | The request may execute immediately. |
| deny | The request is blocked. |
| require_human_confirmation | The request may proceed only after an explicit reviewer decision. |
| require_policy_approval | The request cannot execute until an owner, admin, release approver, or risk reviewer updates approval records. |

Denied or deferred requests must not silently fall back to direct model SDK calls, local credentials, personal keys, or ungoverned tools.

### Output Consumption Gates

For medium-risk and high-risk workflows, the gateway and app contract must distinguish model execution from business consumption. Generated output may be stored and reviewed, but it must not be exported, downstreamed, used as the accepted business result, or used to trigger write actions until the required review state is approved. High-risk paths must also satisfy named approval where the Risk Card requires it.

## Policy Configuration

Policy-as-configuration should be lightweight for MVP.

The gateway may read policy data from Supabase registry records, checked-in non-secret config files, or a combination of both. Secrets must never live in checked-in policy config.

When multiple policy sources exist, the release record must identify the effective policy version. Production policy versions must be approved, immutable for the release, timestamped, and auditable. Runtime caches must expose the effective policy version used for each decision and must fail closed when the effective version cannot be determined.

### Minimum Policy Records

The gateway needs enough policy data to answer:

- which apps are active in each environment
- which prompt versions are approved per app and environment
- which Claude model routes are approved per app and environment
- which MCP tools are approved per app and environment
- which actors or groups have `Use App`, `Use Model Route`, `Execute Tool`, `Review Output`, `Confirm Write Action`, `Approve Risk`, `Approve Release`, and `Admin` permissions
- which tools are read-only vs write-action tools
- which risk levels require human review or named approval
- which policy version was active for a workflow run

Detailed database schema is out of scope for this spec. Conceptual entities should align with `07-governance-registry.md` and `09-storage-evidence.md`.

## Credential Isolation

The gateway owns access to provider and tool credentials.

Apps, templates, prompts, and reviewers should receive neither Claude API keys nor MCP credentials.

### Credential Rules

- Store secrets outside Git, prompts, specs, traces, and model inputs.
- Use environment-managed secrets or an approved secrets manager for runtime credentials.
- Scope credentials by environment.
- Prefer separate production credentials from `dev` and `staging_uat` credentials.
- Do not expose provider raw credentials to Streamlit, browser clients, prompt templates, or MLflow traces.
- Do not include secrets in audit metadata.

If a request contains a value that looks like a secret, the gateway should block or redact it according to the risk/security policy before logging or sending it downstream.

Secret scanning and redaction must run before provider calls, tool calls, audit persistence, MLflow tracing, dashboard metrics, and application logs. High-confidence secrets should deny the request; lower-confidence matches may be redacted with deterministic markers when policy allows.

The gateway also enforces Risk-Card-declared sensitive data declaration on inbound payloads, outbound model/tool inputs, audit metadata, and any MLflow trace metadata it observes. The Risk Card is the single source of truth for what is sensitive; see `08-risk-security-access.md`. Apps that write directly to MLflow or dashboard metrics must apply the same declaration before writing (see `09-storage-evidence.md`).

## Trace, Audit, And Evidence

The gateway must make model/tool activity observable without turning traces into a sensitive-data dumping ground.

### Trace Requirements

- Every workflow run has a workflow run ID.
- Every workflow run has a trace ID.
- Model calls, tool calls, retrieved evidence, generated outputs, and human review decisions link to the workflow run ID and trace ID.
- MLflow stores AI behavior evidence such as model call metadata, latency, token/cost metadata where available, prompt/model experiment links, and evaluation traces.
- Supabase remains the workflow and audit source of truth.

### Required Audit Events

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

### Minimum Gateway Audit Fields

Each gateway audit event should include:

- event ID
- event type
- timestamp
- actor ID
- reviewer ID where applicable
- environment
- app namespace
- asset namespace
- action
- risk level
- workflow run ID
- trace ID
- policy version
- decision outcome
- execution outcome where applicable
- latency where applicable
- token/cost metadata where available
- error code where applicable
- metadata reference

Sensitive payloads should be stored by reference or redacted. Audit logs should capture what happened, who was involved, and which policy governed the decision without unnecessarily storing raw sensitive content.

## Error Handling And Fail-Closed Rules

The gateway must fail closed for production access decisions.

### Fail-Closed Conditions

Production requests must be denied when:

- the app is not registered for production
- the model route is not approved for production
- the tool is not approved for production
- the prompt version is not approved for production
- the actor lacks required permission
- required policy records are missing
- required human review policy is missing
- required write-action confirmation is missing
- the gateway cannot determine the request risk level
- credentials are unavailable or misconfigured

### Runtime Error Behavior

- Provider or tool failures should return structured errors to the app.
- Policy denials should be visible to authorized admins and technical owners.
- Policy denials should not expose secret values or sensitive payloads.
- Failed model/tool calls should still emit audit events when the gateway received the request.
- The app should not retry through an ungoverned path after a gateway denial.

## Environment Behavior

| Environment | Gateway behavior |
|---|---|
| `dev` | Allows mock/sample data, test prompts, low-risk tools, and explicit dev policies. Personal keys are still not a production pattern. |
| `staging_uat` | Requires approved UAT data, approved prompt versions, evaluation traces, and reviewer access. |
| `internal_production` | Requires production-approved app, prompt version, model route, tool policy, owners, SSO/RBAC, audit events, release approval, and rollback path. |

Every gateway decision must include the environment as a trusted input. Production assets, prompts, tools, documents, and credentials must not be used by `dev` or `staging_uat` apps unless explicitly allowed by policy.

## API Contract Shape

Detailed endpoint naming can be decided during implementation, but the MVP should expose a small contract shape through FastAPI.

### Model Call Contract

```text
POST /gateway/model/call
```

Conceptual request:

```json
{
  "actor_context_ref": "session:user_123",
  "app_namespace": "fund_ops.investor_onboarding.document_review_app",
  "environment": "staging_uat",
  "workflow_run_id": "run_abc",
  "trace_id": "trace_xyz",
  "prompt_version_namespace": "fund_ops.investor_onboarding.subscription_doc_prompt_v3",
  "model_route_namespace": "fund_ops.investor_onboarding.claude_route",
  "risk_level": "medium",
  "input_ref": "supabase://workflow_inputs/input_123",
  "output_schema_ref": "schema://document_review_output_v1"
}
```

Conceptual response:

```json
{
  "decision": "allow",
  "workflow_run_id": "run_abc",
  "trace_id": "trace_xyz",
  "model_response_ref": "supabase://outputs/output_123",
  "mlflow_trace_ref": "mlflow://traces/trace_xyz",
  "audit_event_id": "evt_123",
  "metadata": {
    "latency_ms": 1240,
    "input_tokens": 1800,
    "output_tokens": 420,
    "cost_estimate": null
  }
}
```

### Tool Call Contract

```text
POST /gateway/tool/call
```

Conceptual request:

```json
{
  "actor_context_ref": "session:user_123",
  "app_namespace": "fund_ops.investor_onboarding.document_review_app",
  "environment": "staging_uat",
  "workflow_run_id": "run_abc",
  "trace_id": "trace_xyz",
  "tool_namespace": "fund_ops.investor_onboarding.kyc_policy_search_tool",
  "tool_action": "search",
  "derived_classification": "read_only",
  "risk_level": "medium",
  "input_ref": "supabase://tool_inputs/input_456"
}
```

Conceptual response:

```json
{
  "decision": "allow",
  "workflow_run_id": "run_abc",
  "trace_id": "trace_xyz",
  "tool_result_ref": "supabase://tool_results/result_456",
  "audit_event_id": "evt_456",
  "metadata": {
    "latency_ms": 310,
    "tool_version": "v1"
  }
}
```

### Denial Contract

Denied requests should return a structured decision, not a generic provider failure.

```json
{
  "decision": "deny",
  "reason_code": "MODEL_ROUTE_NOT_APPROVED_FOR_ENVIRONMENT",
  "workflow_run_id": "run_abc",
  "trace_id": "trace_xyz",
  "audit_event_id": "evt_789"
}
```

## Template Responsibilities

Templates must integrate with the gateway by configuration.

Each runnable template or hardened app should define:

- required model route namespace
- allowed tool namespaces
- prompt version namespace
- output schema
- risk level default
- evidence/source requirements
- human review requirement
- expected audit events
- evaluation checks for model/tool trace completeness

Templates must not call Claude or MCP providers directly in production paths.

## MVP Acceptance Criteria

The gateway implementation is acceptable for MVP when:

1. The Document Review Assistant routes Claude calls through the gateway.
2. Claude credentials are not present in app code, prompts, specs, Git, Streamlit clients, MLflow traces, or audit payloads.
3. Each workflow run has a workflow run ID and trace ID.
4. Each model call emits an audit event and MLflow trace metadata.
5. Model route approval is checked by app, environment, and prompt version.
6. Model access and tool access can be governed independently.
7. Approved read-only MCP tool calls can be routed through the gateway where used.
8. Unapproved MCP tool calls are denied and audited.
9. Write-action tools are disabled by default.
10. Write-action execution requires explicit reviewer confirmation when enabled.
11. Production requests fail closed when required policy data is missing.
12. Gateway denials do not fall back to personal keys, local credentials, or direct SDK calls.
13. Release promotion can verify model access approval and MCP tool access approval where applicable.
14. Rollback records include the model route, prompt version, and tool-access policy version used by the previous known-good release.

## Related Specs

- Standard app contract: `03-ai-app-contract.md`
- Governance registry and permissions: `07-governance-registry.md`
- Risk and review requirements: `08-risk-security-access.md`
- Storage and trace evidence: `09-storage-evidence.md`
- Human review workflow: `10-human-review-workflow.md`
- Evaluation checks: `11-evaluation-feedback-loop.md`
- Release and rollback requirements: `12-release-cicd-rollback.md`
