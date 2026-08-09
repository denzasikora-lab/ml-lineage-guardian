# ML Lineage Guardian

> **What will break because this source is late — and what must be fixed before live scoring resumes?**

ML Lineage Guardian is an ML change-impact and remediation system. It traces a source-freshness incident through transformations, feature groups, and served models, then returns:

1. the exact assets that are exposed;
2. the failure mode for each asset;
3. a transparent risk score;
4. targeted backfill SQL, publication controls, validation checks, owner, and rollback.

The included demo models a payments source that is 132 minutes late against a 15-minute freshness SLO. Guardian shows that `payment_velocity_15m`, `fraud_velocity_features`, and served model `fraud_risk_v2` are at risk, then generates the exact backfill and publication controls to ship before live scoring resumes.

**Public demo:** [denzasikora-lab.github.io/ml-lineage-guardian](https://denzasikora-lab.github.io/ml-lineage-guardian/)

## The simplest demo

1. Open the public demo.
2. Click the single **Run the demo** button.
3. Read the result:
   - Payment authorizations are 132 minutes late; the source SLO allows 15 minutes.
   - `payment_velocity_15m`, `fraud_velocity_features`, and `fraud_risk_v2` are exposed through lineage.
   - Pause stale online-feature publication and run the generated targeted backfill for the missing window.
   - Confirm the watermark, validate rebuilt counts and online/offline feature parity, then resume publication.

The public page is deterministic and credential-free. The local production API below runs the same scenario through a real API alongside DataHub Core.

## Demo scenarios

The one-page public demo contains six deterministic, synthetic incident stories. They demonstrate lineage-aware detection, impact analysis, and recovery without credentials, DataHub, or external services.

| Scenario | Visual evidence | Risk |
| --- | --- | --- |
| Source freshness SLO breach | `132 min` observed / `15 min` allowed | `100` |
| Online/offline feature desync | offline velocity `18` / online `7` | `90` |
| Duplicate event replay | `124` expected / `248` observed | `80` |
| Partial backfill failure | `1h 17m` complete / `43 min` missing | `75` |
| Out-of-order late event | `09:57` arrives after windows through `10:09` | `70` |
| Stale lineage metadata | pipeline `fraud_risk_v3` / catalog `fraud_risk_v2` | `65` |

## Interface

The interactive demo uses [Konsta UI](https://konstaui.com/) v5 with its React iOS theme, plus a custom liquid-glass treatment for translucent cards, blur, and iPhone-style depth. Konsta UI provides the actual `App`, `Page`, `Block`, `Button`, and `Glass` components; it is not just a visual reference.

**What the button does:** it creates a deterministic late-data incident, traces its three downstream assets, and displays the recovery SQL. On GitHub Pages it runs entirely in the browser and does not connect to DataHub. When the site runs locally, it calls Guardian API on port `8090`. The default `LINEAGE_RESOLUTION_MODE=fixture` preserves deterministic demo output; set it to `datahub` for a read-only, bounded DataHub SDK traversal or `auto` to use DataHub only when configured. Every scan states whether its evidence came from `datahub`, `fixture`, or an `unresolved` live lookup. The API never writes to the catalog.

**What happens under the hood:** the visible glass panel above the scenarios separates configuration from live state. DataHub Core is the source of the lineage graph; the MCP Server gives agents structured access to schemas, owners, dependencies, and downstream ML assets; Agent Context Kit exposes those tools read-only; and Guardian prepares a dry-run payload that still needs human approval for any write. The public page is explicitly a credential-free simulation, not a claim of a live catalog connection.

## What a risk score means

A risk score is only useful when it leads to an action.

| Score | Meaning | What to do |
| --- | --- | --- |
| `0` | Source watermark remains within the freshness SLO | No remediation required. |
| `20` | Online publication is paused while recovery is underway | Backfill the missing window and verify the source watermark before resuming. |
| `100` | A lineage-critical source feed is late with no publication guardrail | Pause stale publication now; backfill the window; run velocity-feature parity validation before live scoring resumes. |

For F-01, the score is transparent: freshness SLO breach (45), served-model exposure (30), three downstream assets (15), and high lineage confidence (10).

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

Open `http://localhost:5173/ml-lineage-guardian/`. When served locally, the page automatically uses `http://localhost:8090`; the health badge shows API and DataHub Core status. API reference: [http://localhost:8090/docs](http://localhost:8090/docs).

Direct API example:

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

## What we learned

The end-to-end lineage graph and DataHub MCP Server are the most useful parts of the integration: they give Guardian agents structured schemas, ownership, dependencies, and downstream ML assets, turning a raw signal into an explainable impact path and an owner-ready remediation.

The initial local setup—connecting DataHub OSS, an MCP-capable client, and Agent Context Kit—takes the most care. The repository therefore documents one end-to-end path from local authentication through agent queries and bounded lineage traversal to reviewable DataHub writeback payloads in [docs/DATAHUB.md](docs/DATAHUB.md).

The longer-term direction is native multi-agent orchestration with first-class MCP support: agents can safely read, reason over, and propose metadata updates with built-in guardrails, human approvals, and audit trails. Guardian deliberately keeps that final write step disabled until an operator enables a scoped integration.

## Architecture

```mermaid
flowchart LR
  Regression[Late source feed] --> Contract[Freshness-SLO check]
  Core[DataHub Core\nmetadata + lineage] --> Context[Agent Context Kit\nread-only context]
  Contract --> Impact[Impact resolver]
  Context --> Impact
  Impact --> Breaks[What breaks\nasset + failure mode]
  Impact --> Fix[What to fix first\nbackfill SQL + publish control + tests]
  Breaks --> API[Guardian API]
  Fix --> API
  API --> Demo[Local UI / public demo]
  API --> Writeback[Reviewable DataHub or GitHub payload]
  MCP[DataHub MCP Server] --> Context
```

GitHub Pages hosts the static public demo. Docker hosts the API locally beside DataHub Core. A future public backend can deploy the same `backend/` container to a runtime with a public URL; the Pages site can target it through the `?api=https://api.example.com` query parameter.

## Sample outputs

All artifacts are deterministic, synthetic, and free of secrets or PII. They use the same authorization-feed freshness breach as the demo.

| Directory | Artifact | How it is used |
| --- | --- | --- |
| [baseline/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/baseline) | Source quality contract and model lineage path | Establishes the healthy baseline before the regression. |
| [breaking-change/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/breaking-change) | Freshness-SLO breach and blast radius | Shows why three downstream assets are exposed. |
| [reports/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/reports) | Structured F-01 risk report | Gives a machine-readable impact record. |
| [generated-fixes/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/generated-fixes) | Backfill plan, SQL, and patch | Gives the engineer the concrete next change. |
| [writeback/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/writeback) | DataHub and GitHub payloads | Keeps writes reviewable and dry-run by default. |
| [screenshots/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/screenshots) | Capture guidance | Keeps the demo visual evidence reproducible. |

See [examples/README.md](examples/README.md) for the full artifact map.

## Video narration

For a six-case walkthrough that fits comfortably inside a 90-second recording, read [docs/VIDEO-SCRIPT.md](docs/VIDEO-SCRIPT.md).

## Verification

```bash
npm test
```

This builds the static page and validates the public demo, required artifacts, all three DataHub configurations, API/compose setup, concrete backfill content, and backend test coverage. For the Python risk-engine tests inside the production image:

```bash
docker compose run --rm guardian-api python -m unittest discover -s tests -v
```

## Deployment

GitHub Actions builds `site/` and deploys it to GitHub Pages at [the public demo URL](https://denzasikora-lab.github.io/ml-lineage-guardian/). All public page assets use relative URLs and work under `/ml-lineage-guardian/`.

The local API is intentionally not represented as publicly deployed. To deploy it, build `backend/` as a container, set `DATAHUB_GMS_URL`, `DATAHUB_GMS_TOKEN`, `LINEAGE_RESOLUTION_MODE`, and a narrow `CORS_ORIGINS` value through the chosen platform’s secret store, then expose `/health` and `/api/scans` through HTTPS.

## License

Copyright 2026 denzasikora-lab. Licensed under the [Apache License 2.0](LICENSE).
