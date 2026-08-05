# Remediation plan for Q-01

**Immediate action:** prevent incomplete account-age values from reaching `fraud_risk_v2` while the payments source is repaired.

1. Deploy `analytics.payment_risk_events_guarded` with the approved fallback of `365` and the `account_age_days_imputed` flag.
2. Update `analytics.payment_risk_events` to consume the guarded field and expose the missingness signal.
3. Update `ml.fraud_features` to materialize `account_age_days_imputed` alongside the guarded feature.
4. Confirm the source stays below the 0.1% null-rate SLO for one release window.
5. Compare imputed and non-imputed feature distributions, then run the `fraud_risk_v2` feature-contract test before removing the guardrail.

## Owners and guardrails

| Step | Proposed owner | Completion evidence |
| --- | --- | --- |
| Guarded view | `team-payments-data` | Migration reviewed and deployed |
| Transformation + feature update | `team-payments-data`, `team-fraud-ml` | Contract scan has no Q-01 |
| Model validation | `team-fraud-ml` | Feature validation report attached |

If the source remains unhealthy, route serving to the last valid feature partition and keep the guarded view active. See `migration.sql` and `source-config.patch` for generated implementation starting points. These fixtures are illustrative and must be reviewed in the target environment.
