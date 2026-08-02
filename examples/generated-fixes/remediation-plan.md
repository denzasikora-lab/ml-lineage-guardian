# Remediation plan for C-01

**Decision:** block destructive removal of `customer_tenure_days` until consumers migrate.

1. Add `customer_tenure_days` as a compatibility projection of `tenure_days` in the source view for one release.
2. Update `analytics.customer_360` to select `tenure_days` and expose the new field to its contract.
3. Update the `ml.churn_features` feature declaration to reference `tenure_days`.
4. Validate feature values for `churn_v4` against the baseline distribution.
5. After validation succeeds and no consumers use the old field, remove the compatibility projection in a separately reviewed migration.

## Owners and guardrails

| Step | Proposed owner | Completion evidence |
| --- | --- | --- |
| Compatibility projection | `team-commerce-data` | Migration reviewed and deployed |
| Transformation + feature update | `team-customer-data`, `team-retention-ml` | Contract scan returns no C-01 |
| Model validation | `team-retention-ml` | Feature validation report attached |

See `migration.sql` and `source-config.patch` for generated implementation starting points. These fixtures are illustrative and must be reviewed in the target environment.
