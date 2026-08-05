# Production runbook: from late source feed to concrete recovery

ML Lineage Guardian answers one operational question:

> **What will break because this source is late, and what must be fixed before live scoring resumes?**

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

Open the local site with `npm run dev`, then use `http://localhost:5173/ml-lineage-guardian/`.

1. Click the single **Run the demo** button. It creates the deterministic late-source-feed incident and requests the scan from the local API.
2. Read the result in this order:
   - **What breaks:** `payment_velocity_15m`, `fraud_velocity_features`, and served model `fraud_risk_v2`.
   - **Why:** authorization events are 132 minutes late, exceeding the 15-minute freshness SLO.
   - **Fix to ship first:** pause stale online-feature publication and run the generated backfill for the missing window.
   - **Then validate:** verify the source watermark twice, compare rebuilt event counts, run the model velocity-feature parity test, then resume publication.

When the site is served from `localhost`, it automatically calls `http://localhost:8090`. On GitHub Pages it uses the same deterministic flow without requiring your local API.

## 4. Run the API directly

```bash
curl -X POST http://localhost:8090/api/scans \
  -H 'Content-Type: application/json' \
  -d '{
    "source_asset": "payments.prod.authorizations",
    "freshness_field": "event_time",
    "change_type": "freshness_slo_breach",
    "observed_lag_minutes": 132,
    "maximum_lag_minutes": 15,
    "publish_guardrail_active": false
  }'
```

The response contains `risk_score: 100`, all three affected assets, targeted backfill SQL, publication configuration edits, validation steps, owner, and rollback. This is actionable: the engineer knows what to run before live scoring resumes.

To demonstrate controlled recovery, send the same request with `"publish_guardrail_active": true`. Risk becomes `20`, no asset is listed as immediately broken, and the response tells the team how to safely resume publication after recovery.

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
