# ML Lineage Guardian

> **What will break because of this data-quality regression — and what must be fixed first?**

ML Lineage Guardian is an ML change-impact and remediation system. It does **not** reduce a production incident to a pass/fail approval. It traces a data-quality regression through transformations, feature groups, and served models, then returns:

1. the exact assets that are exposed;
2. the failure mode for each asset;
3. a transparent risk score;
4. guardrail SQL, consumer configuration changes, validation checks, owner, and rollback.

The included demo models a payments source that starts emitting `account_age_days` as null for 18% of events, against a 0.1% SLO. Guardian shows that `payment_risk_events`, `fraud_features`, and served model `fraud_risk_v2` are at risk, then generates a guarded view with an imputation flag to ship before the next scoring run.

**Public demo:** [denzasikora-lab.github.io/ml-lineage-guardian](https://denzasikora-lab.github.io/ml-lineage-guardian/)

## The simplest demo

1. Open the public demo.
2. Click **Simulate quality regression**.
3. Click **Show impact and fix**.
4. Explain the result:
   - `account_age_days` is 18% null; the source SLO allows 0.1%.
   - `payment_risk_events`, `fraud_features`, and `fraud_risk_v2` are exposed through lineage.
   - Ship the generated guarded view: it creates a documented fallback value and an `account_age_days_imputed` flag.
   - Repair the source, compare feature distributions, run the feature-contract test, and remove the guardrail only after one healthy release window.

The public page is deterministic and credential-free. The local production API below runs the same scenario through a real API alongside DataHub Core.

## What a risk score means

A risk score is only useful when it leads to an action.

| Score | Meaning | What to do |
| --- | --- | --- |
| `0` | Observed null rate stays within the source quality contract | No remediation required. |
| `20` | A guarded view and missingness flag contain immediate impact | Repair the source and keep monitoring before removing the guardrail. |
| `100` | A lineage-critical field breaches its null-rate SLO with no guardrail | Ship the generated guarded view now; add the missingness feature; run feature-contract validation before the next model run. |

For Q-01, the score is transparent: null-rate SLO breach (45), served-model exposure (30), three downstream assets (15), and high lineage confidence (10).

## Production run: DataHub Core + API

The repository includes a FastAPI service on port `8090`. It probes the running DataHub Core, exposes DataHub Agent Context Kit status, and returns complete impact reports. It is designed to run beside the existing DataHub Docker stack.

Prerequisites: Docker Desktop, Node.js 20+, and a running DataHub Core at `http://localhost:8080`.

```bash
git clone https://github.com/denzasikora-lab/ml-lineage-guardian.git
cd ml-lineage-guardian
cp .env.example .env
docker compose up --build
```

In a second terminal:

```bash
npm run dev
```

Open `http://localhost:4173`. When served locally, the page automatically uses `http://localhost:8090`; the health badge shows API and DataHub Core status. API reference: [http://localhost:8090/docs](http://localhost:8090/docs).

Direct API example:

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

Detailed steps, expected outputs, and DataHub verification: [docs/PRODUCTION.md](docs/PRODUCTION.md).

## Required DataHub components

All three DataHub components are included and deliberately separated by responsibility:

| Component | Included implementation | How it helps Guardian |
| --- | --- | --- |
| **DataHub OSS / Core Platform** | `datahub/Makefile`, Docker-compatible API configuration, live GMS health probe | Metadata and lineage system of record; the API confirms Core reachability. |
| **DataHub MCP Server** | `datahub/mcp.client.example.json` using `uvx mcp-server-datahub@latest` | Lets an AI agent search catalog metadata, inspect schemas, and traverse lineage. |
| **DataHub Agent Context Kit** | `datahub-agent-context[langchain]` in API dependencies and read-only status endpoint | Gives an agent read-only tools for assets, lineage, ownership, quality signals, and context. |

Start a fresh local Core instance only when needed:

```bash
cd datahub
make install
make core-up
```

Configure the MCP template with a locally stored DataHub token; do not commit a real token. The default Agent Context Kit path uses `include_mutations=False`, so a scan cannot silently alter catalog metadata. See [docs/DATAHUB.md](docs/DATAHUB.md).

## Architecture

```mermaid
flowchart LR
  Regression[Observed null-rate regression] --> Contract[Quality-contract check]
  Core[DataHub Core\nmetadata + lineage] --> Context[Agent Context Kit\nread-only context]
  Contract --> Impact[Impact resolver]
  Context --> Impact
  Impact --> Breaks[What breaks\nasset + failure mode]
  Impact --> Fix[What to fix first\nguarded SQL + config + tests]
  Breaks --> API[Guardian API]
  Fix --> API
  API --> Demo[Local UI / public demo]
  API --> Writeback[Reviewable DataHub or GitHub payload]
  MCP[DataHub MCP Server] --> Context
```

GitHub Pages hosts the static public demo. Docker hosts the API locally beside DataHub Core. A future public backend can deploy the same `backend/` container to a runtime with a public URL; the Pages site can target it through the `?api=https://api.example.com` query parameter.

## Sample outputs

All artifacts are deterministic, synthetic, and free of secrets or PII. They use the same `account_age_days` null-rate regression as the demo.

| Directory | Artifact | How it is used |
| --- | --- | --- |
| [baseline/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/baseline) | Source quality contract and model lineage path | Establishes the healthy baseline before the regression. |
| [breaking-change/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/breaking-change) | Nullability contract diff and blast radius | Shows why three downstream assets are exposed. |
| [reports/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/reports) | Structured Q-01 risk report | Gives a machine-readable impact record. |
| [generated-fixes/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/generated-fixes) | Guardrail plan, SQL, and patch | Gives the engineer the concrete next change. |
| [writeback/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/writeback) | DataHub and GitHub payloads | Keeps writes reviewable and dry-run by default. |
| [screenshots/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/screenshots) | Capture guidance | Keeps the demo visual evidence reproducible. |

See [examples/README.md](examples/README.md) for the full artifact map.

## Verification

```bash
npm test
```

This builds the static page and validates the public demo, required artifacts, all three DataHub configurations, API/compose setup, concrete guardrail content, and backend test coverage. For the Python risk-engine tests inside the production image:

```bash
docker compose run --rm guardian-api python -m unittest discover -s tests -v
```

## Deployment

GitHub Actions builds `site/` and deploys it to GitHub Pages at [the public demo URL](https://denzasikora-lab.github.io/ml-lineage-guardian/). All public page assets use relative URLs and work under `/ml-lineage-guardian/`.

The local API is intentionally not represented as publicly deployed. To deploy it, build `backend/` as a container, set `DATAHUB_GMS_URL`, `DATAHUB_GMS_TOKEN`, and a narrow `CORS_ORIGINS` value through the chosen platform’s secret store, then expose `/health` and `/api/scans` through HTTPS.

## License

Copyright 2026 denzasikora-lab. Licensed under the [Apache License 2.0](LICENSE).
