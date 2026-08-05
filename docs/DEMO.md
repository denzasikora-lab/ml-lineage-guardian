# Demo guide

The demo gives the team a concrete answer to: **what breaks, why it breaks, and what to fix first.**

1. Open the public site, or start the local site with `npm run dev`.
2. Optional production mode: start `docker compose up --build` first. The local site will use the API and report DataHub Core health.
3. Select **Simulate late source feed**. This delays the `event_time` watermark in `payments.prod.authorizations` to 132 minutes, beyond its 15-minute SLO.
4. Select **Show impact and fix**.
5. Present the finding in four sentences:
   - `payment_velocity_15m` omits recent authorizations from its aggregates.
   - `fraud_velocity_features` undercount current payment activity.
   - Served model `fraud_risk_v2` can miss rapid authorization bursts because it scores stale features.
   - Pause publication, run the generated backfill, validate watermark and feature parity, then resume publication.

Expected result: F-01, risk score 100, three affected assets, backfill SQL, publication configuration patch, validation checklist, owner, and rollback instruction. No runtime secret or PII is needed.

Use **Reset demo** to restore the safe baseline. See [PRODUCTION.md](PRODUCTION.md) for API commands and DataHub verification.
