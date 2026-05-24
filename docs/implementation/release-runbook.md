# Release Runbook

## Promotion Sequence

`dev build/test -> staging_uat gated promote -> internal_production manual + hard-gate approval`

Fail closed when any required evidence is missing:

- approved AI App Contract
- approved production Risk Card
- hard evaluation gate pass
- audit coverage equals `1.0`
- rollback rehearsal evidence
- owner approvals and release approver decision

## Rollback Restore Set

Rollback restores the previous approved release record rather than mutating the failed release. The rollback owner must restore:

- app version and container image
- prompt version
- model route
- tool-access policy version and effective policy version
- release configuration

The rollback smoke test records the restored release version, last-tested timestamp, and owner acknowledgement.
