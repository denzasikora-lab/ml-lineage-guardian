# Demo guide

The demo uses only synthetic metadata. It neither collects data nor calls an external API.

1. Open the local site with `npm run dev`, or use the published Pages URL after deployment.
2. Select **Reset demo**. The console confirms a safe catalog with 42 assets and 3 models.
3. Select **Simulate breaking change**. This renames `orders_raw.customer_tenure_days` to `tenure_days` without an alias.
4. Select **Run full scan**. The console resolves the lineage path:
   `orders_raw → customer_360 → churn_features → churn_v4`.
5. Inspect the critical finding and use the artifact links to review the JSON risk report, migration SQL, configuration patch, GitHub payload, and DataHub payload.

Expected result: a critical C-01-like result showing one changed source, two affected transformations, one served model, and no runtime secrets or PII.

Use **Reset demo** at any time to restore the safe scenario.
