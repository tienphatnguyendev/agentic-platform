# Release Runbook

## Rollback Restore Set

Rollback restores the previous approved release record rather than mutating the failed release. The rollback owner must restore:

- app version and container image
- prompt version
- model route
- tool-access policy version and effective policy version
- release configuration

The rollback smoke test records the restored release version, last-tested timestamp, and owner acknowledgement.
