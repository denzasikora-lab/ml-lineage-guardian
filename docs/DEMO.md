# Demo guide

The demo is not trying to decide whether a change is acceptable. It gives the team a concrete answer to: **what breaks, why it breaks, and what to fix first.**

1. Open the public site, or start the local site with `npm run dev`.
2. Optional production mode: start `docker compose up --build` first. The local site will use the API and report DataHub Core health.
3. Select **Simulate breaking change**. This renames `orders_raw.customer_tenure_days` to `tenure_days` without an alias.
4. Select **Show impact and fix**.
5. Present the finding in four sentences:
   - `customer_360` fails because its SQL asks for a missing column.
   - `churn_features` cannot materialize the tenure feature.
   - Served model `churn_v4` can receive a missing or null input, so predictions are unreliable.
   - Ship the supplied compatibility view, migrate consumers, validate values for one release, then remove the alias.

Expected result: C-01, risk score 100, three affected assets, migration SQL, consumer configuration patch, validation checklist, owner, and rollback instruction. No runtime secret or PII is needed.

Use **Reset demo** to restore the safe baseline. See [PRODUCTION.md](PRODUCTION.md) for API commands and DataHub verification.
