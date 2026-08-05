# Production runbook: from quality regression to concrete fix

ML Lineage Guardian answers one operational question:

> **What will break because of this data-quality regression, and what must be fixed first?**

The project has two runnable surfaces:

- GitHub Pages is the public, deterministic demo.
- `guardian-api` is the local production API, designed to run beside DataHub Core in Docker.

## 1. Confirm DataHub Core is running

The existing local DataHub infrastructure must expose:

- GMS: `http://localhost:8080`
- DataHub UI: `http://localhost:9002`

If it is not already running, use the official DataHub quickstart from `datahub/`:

```bash
cd datahub
make install
make core-up
```

## 2. Start the Guardian production API

From the repository root:

```bash
cp .env.example .env
docker compose up --build
```

Do not commit `.env`. Add `DATAHUB_GMS_TOKEN` only when a DataHub token is available; the API can still report Core reachability without printing or storing it.

Open the API reference at [http://localhost:8090/docs](http://localhost:8090/docs). Confirm the health response:

```bash
curl http://localhost:8090/health
```

Expected: `status: ok`, plus a DataHub Core reachability report.

## 3. Run the simplest convincing demo

Open the local site with `npm run dev`, then use `http://localhost:4173`.

1. Click **Simulate quality regression**.
2. Click **Show impact and fix**.
3. Read the result in this order:
   - **What breaks:** `payment_risk_events`, `fraud_features`, and served model `fraud_risk_v2`.
   - **Why:** `account_age_days` is 18% null, exceeding its 0.1% data-quality SLO.
   - **Fix to ship first:** deploy the guarded view that uses the approved fallback and records `account_age_days_imputed`.
   - **Then validate:** verify the source null rate for one release, compare feature distributions, run the model feature-contract test, then remove the guardrail.

When the site is served from `localhost`, it automatically calls `http://localhost:8090`. On GitHub Pages it uses the same deterministic flow without requiring your local API.

## 4. Run the API directly

```bash
curl -X POST http://localhost:8090/api/scans \
  -H 'Content-Type: application/json' \
  -d '{
    "source_asset": "payments.prod.transaction_events",
    "field_name": "account_age_days",
    "change_type": "null_rate_regression",
    "baseline_null_rate": 0.0,
    "observed_null_rate": 0.18,
    "maximum_null_rate": 0.001,
    "guardrail_present": false
  }'
```

The response contains `risk_score: 100`, all three affected assets, guardrail SQL, configuration edits, validation steps, owner, and rollback. This is actionable: the engineer knows what to deploy before the next scoring run.

To demonstrate controlled recovery, send the same request with `"guardrail_present": true`. Risk becomes `20`, no asset is listed as immediately broken, and the response tells the team how to safely remove the guardrail after recovery.

## 5. Verify required DataHub components

| Component | Check |
| --- | --- |
| DataHub OSS / Core Platform | `curl http://localhost:8080/health` returns successfully; UI opens on port 9002. |
| DataHub MCP Server | Configure `datahub/mcp.client.example.json` in an MCP client, with locally stored `DATAHUB_GMS_TOKEN`. |
| DataHub Agent Context Kit | Call `GET /api/agent-context/status`; with a token, call `/api/agent-context/status?verify_connection=true`. It builds only read-only tools. |

## Safety model

- The default scan never writes to DataHub.
- `POST /api/writeback` defaults to a reviewable dry-run payload.
- A production DataHub mutation must be implemented only through a dedicated, scoped service account after reviewing that payload.
- No endpoint exposes a token, and `.env` is ignored by Git.
