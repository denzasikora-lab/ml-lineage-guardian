# ML Lineage Guardian

> **What will break because of this data change — and what must be fixed first?**

ML Lineage Guardian is an ML change-impact and remediation system. It does **not** answer “can this change be approved?”. It traces a proposed schema change through transformations, feature groups, and served models, then returns:

1. the exact assets that break;
2. the failure mode for each asset;
3. a transparent risk score;
4. compatibility SQL, consumer configuration changes, validation checks, owner, and rollback.

For example, renaming `customer_tenure_days` to `tenure_days` without an alias does not produce a vague “critical” badge. Guardian states that `customer_360` fails, `churn_features` cannot materialize, and served model `churn_v4` can receive a null input. It then generates the compatibility view that stops the breakage.

**Public demo:** [denzasikora-lab.github.io/ml-lineage-guardian](https://denzasikora-lab.github.io/ml-lineage-guardian/)

## The simplest demo

1. Open the public demo.
2. Click **Simulate breaking change**.
3. Click **Show impact and fix**.
4. Explain the result:
   - The old column disappears.
   - `customer_360`, `churn_features`, and `churn_v4` are affected.
   - The first fix is a compatibility alias: `tenure_days AS customer_tenure_days`.
   - Migrate consumers, validate feature values for one release, then remove the alias.

The public page is deterministic and credential-free. The local production API below runs the same scenario through a real API alongside DataHub Core.

## What a risk score means

A risk score is only useful when it leads to an action.

| Score | Meaning | What to do |
| --- | --- | --- |
| `0` | No contract change detected | No remediation required. |
| `20` | Controlled migration; compatibility alias exists | Migrate consumers and schedule alias removal only after validation. |
| `100` | A lineage-critical field disappears with no compatibility path | Ship the generated alias SQL now; patch consumers; run feature-contract validation before the next model run. |

For C-01, the score is transparent: incompatible contract change (45), served-model exposure (30), three downstream assets (15), and high lineage confidence (10).

## Production run: DataHub Core + API

The repository includes a real FastAPI service that listens on port `8090`, probes the running DataHub Core, exposes DataHub Agent Context Kit status, and returns complete impact reports. It is designed to run beside the existing DataHub Docker stack.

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
    "source_asset": "warehouse.prod.orders_raw",
    "previous_column": "customer_tenure_days",
    "replacement_column": "tenure_days",
    "change_type": "column_renamed",
    "compatibility_alias_present": false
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
  Change[Proposed source change] --> Diff[Contract diff]
  Core[DataHub Core\nmetadata + lineage] --> Context[Agent Context Kit\nread-only context]
  Diff --> Impact[Impact resolver]
  Context --> Impact
  Impact --> Breaks[What breaks\nasset + failure mode]
  Impact --> Fix[What to fix first\nSQL + config + tests]
  Breaks --> API[Guardian API]
  Fix --> API
  API --> Demo[Local UI / public demo]
  API --> Writeback[Reviewable DataHub or GitHub payload]
  MCP[DataHub MCP Server] --> Context
```

GitHub Pages hosts the static public demo. Docker hosts the API locally beside DataHub Core. A future public backend can deploy the same `backend/` container to a runtime with a public URL; the Pages site can target it through the `?api=https://api.example.com` query parameter.

## Sample outputs

All artifacts are deterministic, synthetic, and free of secrets or PII. They use the same `customer_tenure_days` rename as the demo.

| Directory | Artifact | How it is used |
| --- | --- | --- |
| [baseline/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/baseline) | Source contract and model lineage path | Establishes what is safe before a change. |
| [breaking-change/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/breaking-change) | Schema diff and blast radius | Shows why three downstream assets are exposed. |
| [reports/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/reports) | Structured C-01 risk report | Gives a machine-readable impact decision record. |
| [generated-fixes/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/generated-fixes) | Remediation plan, SQL, and patch | Gives the engineer the concrete next change. |
| [writeback/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/writeback) | DataHub and GitHub payloads | Keeps writes reviewable and dry-run by default. |
| [screenshots/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/screenshots) | Capture guidance | Keeps the demo visual evidence reproducible. |

See [examples/README.md](examples/README.md) for the full artifact map.

## Verification

```bash
npm test
```

This builds the static page and validates the public demo, required artifacts, all three DataHub configurations, API/compose setup, concrete remediation content, and backend test coverage. For the Python risk-engine tests inside the production image:

```bash
docker compose run --rm guardian-api python -m unittest discover -s tests -v
```

## Deployment

GitHub Actions builds `site/` and deploys it to GitHub Pages at [the public demo URL](https://denzasikora-lab.github.io/ml-lineage-guardian/). All public page assets use relative URLs and work under `/ml-lineage-guardian/`.

The local API is intentionally not represented as publicly deployed. To deploy it, build `backend/` as a container, set `DATAHUB_GMS_URL`, `DATAHUB_GMS_TOKEN`, and a narrow `CORS_ORIGINS` value through the chosen platform’s secret store, then expose `/health` and `/api/scans` through HTTPS.

## License

Copyright 2026 denzasikora-lab. Licensed under the [Apache License 2.0](LICENSE).
