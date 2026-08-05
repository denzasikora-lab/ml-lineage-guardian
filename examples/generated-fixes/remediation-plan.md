# Remediation plan for F-01

1. Pause online publication of `fraud_velocity_features`.
2. Backfill `payment_velocity_15m` for the missing authorization window.
3. Confirm `event_time` watermark lag is at or below 15 minutes twice in succession.
4. Compare rebuilt authorization counts with the source and run `fraud_risk_v2` online/offline feature parity.
5. Resume publication only after all checks pass; otherwise retain the last healthy feature snapshot.

| Step | Owner | Evidence |
| --- | --- | --- |
| Publish pause + backfill | `team-payments-data` | Reviewed job output |
| Feature parity | `team-fraud-ml` | Contract test report |
