# Release, CI/CD, And Rollback

## Purpose

This spec owns environments, runtime packaging, GitHub Actions CI/CD, production promotion gates, and rollback requirements.

## Environments

The MVP uses:

```text
dev -> staging_uat -> internal_production
```

Canonical environment values are:

| Environment value | Display name | Purpose |
|---|---|---|
| `dev` | Dev | Local and early internal testing with mock/sample data. |
| `staging_uat` | Staging/UAT | Governed UAT with approved reviewers, evaluation traces, and staging policy. |
| `internal_production` | Internal Production | Production-approved internal app with SSO/RBAC, owners, release approval, and rollback path. |

## Requirement Levels

| Phase label | Release requirement | Required evidence |
|---|---|---|
| Phase 1 demo | The Document Review app runs locally from Docker and demonstrates the workflow with sample inputs. | Local run evidence and demo workflow records. |
| Phase 2 governed MVP | Promotion to `staging_uat` requires completed intake, Risk Card for UAT, AI App Contract ready for UAT, registry records, policy version, evaluation run, and UAT reviewer access. | `staging_uat` release record, evaluation run ID, and UAT approval evidence. |
| Production gate | Promotion to `internal_production` requires approved production AI App Contract, approved production AI Risk Card, release manifest, hard-gate evidence, SSO/RBAC, audit coverage, rollback evidence, and owner approvals. | Production release record and production readiness checklist. |

## Runtime Choice

Use Docker as the packaging and runtime standard for the MVP.

The MVP app must run from a Docker image locally and be ready for deployment to a managed container/app service. Kubernetes is not required for MVP.

## CI/CD Requirements

GitHub Actions should:

- build Docker images
- run unit tests
- run integration checks
- run basic AI evaluation checks
- run secret scanning on every build (high-confidence secret matches block the build; canonical secret policy lives in `08-risk-security-access.md`)
- deploy to dev
- promote to `staging_uat`
- promote to internal production after approval
- support rollback

## Promotion Requirements

Promotion to internal production requires:

- Prototype Spec completed
- AI App Contract approved for production
- AI Risk Card approved for production
- business owner assigned
- technical owner assigned
- rollback owner assigned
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

**Hard automated gates.** Canonical definitions live in the Evaluation Gate Policy table in `11-evaluation-feedback-loop.md`. Release promotion verifies the hard gates from the release-linked evaluation run. CI must also run unit tests, integration checks, and the secret-scanning gate listed in CI/CD Requirements above.

**Manual approval gates:**

- business owner approval
- technical owner approval
- rollback owner acknowledgement
- release approver approval from the AI Risk Card
- risk reviewer approval for high-risk apps

### Production Release Evidence

The production release record must include:

- release version
- approved AI App Contract version
- approved production AI Risk Card version
- container image reference
- prompt version
- model route version
- tool-access policy version where applicable
- effective policy version
- evaluation run ID and hard-gate result
- audit event coverage check
- SSO/RBAC check
- rollback manifest and last-tested timestamp
- release approver and owner approvals

Approved release records are immutable. Changes after approval require a new release record. Rollback restores a previous release record; it does not modify an existing one.

### Production Readiness Checklist

This is the canonical production readiness checklist. Risk-specific items are summarized in `08-risk-security-access.md` and link back here.

Before internal production release, the app must satisfy:

- AI App Contract approved for production
- AI Risk Card approved for production
- risk level assigned and justified
- business owner assigned
- technical owner assigned
- rollback owner assigned
- release approver recorded
- required owners named
- template selected
- model access approved
- MCP tool access approved where applicable
- production prompt version approved
- production policy version approved
- SSO/RBAC configured
- required permissions mapped to user groups
- write-action tools disabled or explicitly approved with confirmation flow
- human review flow working where required
- named approval configured for high-risk apps
- sensitive data declarations configured (see `08-risk-security-access.md`)
- trace redaction configured where needed
- audit event emission enabled
- secret scanning passes in CI
- hard evaluation gates pass on the release dataset version
- rollback owner and rollback path documented
- rollback rehearsal evidence recorded

## Rollback Requirements

Production apps must support rollback of:

- app version
- container image
- prompt version
- tool-access policy version
- release configuration

MVP rollback target: restore the previous known-good production configuration within 30 minutes during business hours.

Rollback may be manual in MVP, but the runbook must identify the exact container image, prompt version, policy version, and release configuration to restore.

Rollback evidence required before production promotion:

- versioned release manifest
- previous known-good app version, container image, prompt version, model route, tool policy, and release configuration
- `staging_uat` rollback rehearsal result
- last-tested timestamp
- rollback smoke test result
- trigger criteria for manual rollback
- rollback owner acknowledgement
- schema/data migration compatibility note

Schema and storage changes must be backward-compatible for the previous known-good app version or include explicit migration rollback notes. Destructive schema changes are not production-ready without a rollback plan.

## Related Specs

- Prototype Spec: `02-intake-contract.md`
- AI app contract: `03-ai-app-contract.md`
- Gateway and access approval: `06-model-tool-access-gateway.md`
- Governance, audit events, and permissions: `07-governance-registry.md`
- AI Risk Card and SSO/RBAC: `08-risk-security-access.md`
- Evaluation gates: `11-evaluation-feedback-loop.md`
