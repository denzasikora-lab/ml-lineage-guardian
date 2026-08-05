# Demo guide

The demo gives the team a concrete answer to: **what breaks, why it breaks, and what to fix first.**

1. Open the public site, or start the local site with `npm run dev`.
2. Optional production mode: start `docker compose up --build` first. The local site will use the API and report DataHub Core health.
3. Select **Simulate quality regression**. This raises the `account_age_days` null rate in `payments.prod.transaction_events` from its healthy baseline to 18%.
4. Select **Show impact and fix**.
5. Present the finding in four sentences:
   - `payment_risk_events` produces corrupted account-age segments.
   - `fraud_features` can materialize incomplete feature vectors.
   - Served model `fraud_risk_v2` receives a feature distribution it was not trained for, so scores are unreliable.
   - Ship the guarded view and missingness flag, repair the source, validate the feature distribution for one release, then remove the guardrail.

Expected result: Q-01, risk score 100, three affected assets, guardrail SQL, consumer configuration patch, validation checklist, owner, and rollback instruction. No runtime secret or PII is needed.

Use **Reset demo** to restore the safe baseline. See [PRODUCTION.md](PRODUCTION.md) for API commands and DataHub verification.
