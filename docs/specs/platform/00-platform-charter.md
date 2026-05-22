# Platform Charter

## Purpose

Build a **Minimum Viable Agentic Platform** that helps business teams convert valuable Claude-first prototypes into trusted internal AI workflows.

The platform is not designed to replace Claude as the creative prototyping space. Business users continue using Claude to explore ideas, prompts, and workflow logic. When a prototype proves valuable, the AI Enablement team uses this platform to harden it into an internal app with governance, security, human review, evaluation, auditability, and release control.

Core message:

> We are not building one AI app. We are building a repeatable hardening path for many Claude-first business prototypes.

## Problem Statement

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

## Goals

1. Support many internal AI use cases through reusable platform patterns.
2. Keep Claude as the main business prototyping space.
3. Convert approved Claude prototypes into hardened internal apps.
4. Provide reusable templates for common workflow categories.
5. Standardize model access, tool access, UI, review, evaluation, audit, and release.
6. Apply Unity Catalog-inspired governance to agentic assets.
7. Use lightweight implementation first, not a full enterprise catalog or self-service portal.
8. Provide business-value visibility, not only technical monitoring.
9. Keep the MVP simple enough to build, demo, and explain clearly.

## Non-Goals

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

## Users

### Business Builders / Operations Users

They prototype workflows in Claude and provide workflow knowledge, examples, feedback, and business success criteria.

### AI Enablement Team

They review prototypes, classify risk, select templates, harden apps, configure governance, manage release quality, and operate the platform pattern.

### Business Reviewers / Domain Experts

They validate AI outputs, approve or reject results, correct outputs, and provide feedback for evaluation improvement.

### Technical Owners / Risk Reviewers / Platform Admins

They approve releases, review access policies, manage owners, monitor audit events, and enforce governance controls.

## Related Specs

- System architecture: `01-system-architecture.md`
- Intake contract: `02-intake-contract.md`
- Delivery scope and acceptance: `14-deliverables-roadmap-acceptance.md`
