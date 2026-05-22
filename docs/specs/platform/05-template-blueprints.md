# Template Blueprints

## Purpose

The MVP provides three reusable templates, but only one is fully runnable in the MVP.

Template maturity for MVP:

- Document Review Assistant: fully working demo app and reusable template.
- Internal Knowledge / RAG Assistant: starter blueprint only.
- Structured Workflow Assistant: starter blueprint only.

Canonical runnable Document Review requirements live in `04-document-review-assistant.md`.

## Internal Knowledge / RAG Assistant

Starter blueprint in MVP.

### Use Cases

- policy Q&A
- internal knowledge assistant
- procedure lookup
- team documentation search

### Key Capabilities

- knowledge source connection
- retrieval-based answer generation
- source citation
- human feedback
- evaluation pack

## Structured Workflow Assistant

Starter blueprint in MVP.

### Use Cases

- checklist automation
- guided decision workflow
- form-to-output processing
- structured task support

### Key Capabilities

- defined input contract
- structured output schema
- optional tool calls
- human review
- workflow state tracking

## Blueprint Boundary

These blueprints should not be treated as fully runnable production apps in the MVP. When hardened later, they must conform to `03-ai-app-contract.md` and the same governance, review, evaluation, and release requirements as other internal apps.

Starter blueprints are not required to satisfy `04-document-review-assistant.md` acceptance criteria; that gate applies only to the runnable Document Review Assistant. Blueprint acceptance is satisfied by the artifacts listed in this spec.

## MVP Blueprint Artifacts

Starter blueprints are Phase 2 governed MVP design assets, not Phase 1 runnable apps or Production gate deliverables.

Each starter blueprint should include:

- intended use cases and non-goals
- expected input and output contract outline
- starter prompt and model-route assumptions
- expected evidence/source pattern
- expected review policy and reviewer role outline
- expected evaluation-pack outline or fixture stub
- allowed tool categories, if any
- known hardening gaps before runnable implementation

Starter blueprints do not need a runnable Streamlit review UI, executable evaluation pack, production release record, or rollback evidence until a specific app is hardened from the blueprint.
