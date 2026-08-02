# ML Lineage Guardian

> Catch breaking data changes before models feel them.

ML Lineage Guardian is an interactive, static reference implementation for explaining the impact of a data-contract change on downstream ML assets. It turns a source schema diff into lineage paths, a structured risk report, remediation guidance, and write-back payloads that can be reviewed by data and ML teams.

**Demo target:** [https://denzasikora-lab.github.io/ml-lineage-guardian/](https://denzasikora-lab.github.io/ml-lineage-guardian/) — the GitHub Pages workflow in this repository publishes this URL after the first successful push to `main`. Until that workflow has run, use the local demo below; no live deployment is claimed by this repository.

## What judges can test

- Reset the synthetic catalog to a known-safe baseline.
- Simulate a lineage-critical schema rename.
- Run a deterministic full scan and inspect the critical finding and blast radius.
- Open the static [health endpoint](site/health.json) (`/health.json` on the published site).
- Inspect every generated artifact without executing the demo in [examples/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples).

## Quick start

Prerequisite: Node.js 20 or newer. The demo deliberately has no runtime or build dependencies.

```bash
git clone https://github.com/denzasikora-lab/ml-lineage-guardian.git
cd ml-lineage-guardian
npm run dev
```

Open `http://localhost:4173`. Choose **Simulate breaking change**, then **Run full scan**. The finding should identify the rename of `orders_raw.customer_tenure_days`, its three-hop lineage path, and the exposed `churn_v4` model.

To make the exact Pages artifact locally:

```bash
npm test
```

This copies the static site to `dist/` and asserts that the demo, health payload, Pages workflow, Apache license, and sample risk report are present.

## Architecture

The GitHub Pages demo runs entirely in the browser so judges can test it without credentials or a backend. Its contract mirrors a deployable service architecture:

```mermaid
flowchart LR
  S[Source schema snapshot] --> D[Diff engine]
  C[Catalog + lineage metadata] --> R[Risk resolver]
  D --> R
  R --> F[Structured finding]
  R --> P[Remediation planner]
  F --> UI[Static interactive demo]
  P --> A[Examples / write-back payloads]
```

The production-oriented split and API contracts are described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The current public demo has a static `/health.json` health document; a service-backed deployment would expose the same contract at `/api/health` and move scan execution behind an authenticated API.

## DataHub integration

The repository includes all three required DataHub layers under [`datahub/`](datahub/):

- **DataHub OSS / Core Platform** — reproducible local quickstart for the metadata graph, GMS, UI, Elasticsearch, MySQL, and Kafka.
- **DataHub MCP Server** — a self-hosted MCP client template for metadata search and lineage traversal through `mcp-server-datahub`.
- **DataHub Agent Context Kit** — a read-only Python starter that builds context-aware lineage tools from `datahub-agent-context[langchain]`.

Follow [docs/DATAHUB.md](docs/DATAHUB.md) to run the local Core platform, configure secrets locally, validate the Agent Context Kit connection, and attach the MCP server to an agent. The default code path is read-only; no DataHub mutation occurs without an explicit change.

## Sample outputs

All examples are deterministic, synthetic, and free of secrets or PII. They model the same `customer_tenure_days` rename used in the interactive demo.

| Directory | What it contains | Generated from |
| --- | --- | --- |
| [baseline/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/baseline) | Catalog and contract snapshots; model lineage path | Known-safe synthetic catalog |
| [breaking-change/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/breaking-change) | Compatibility verdict and impacted assets | Contract comparison against the baseline |
| [reports/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/reports) | Structured critical-risk report | Diff plus resolved downstream lineage |
| [generated-fixes/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/generated-fixes) | Remediation plan, migration SQL, configuration patch | Finding C-01 remediation planner |
| [writeback/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/writeback) | GitHub issue and DataHub write-back payloads | Finding C-01 integration serializer |
| [screenshots/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/screenshots) | A deterministic local capture of the interactive demo | Static build preview |

See [examples/README.md](examples/README.md) for the artifact map and reproducibility notes.

## Deployment

GitHub Actions builds `site/` to `dist/` and publishes it with GitHub Pages. The HTML uses relative asset URLs, so it is compatible with the required `/ml-lineage-guardian/` base path.

1. Push this repository’s `main` branch.
2. In **Settings → Pages**, set **Source** to **GitHub Actions** (one-time repository setting).
3. Wait for the **Deploy GitHub Pages** workflow to succeed.
4. Verify [the target URL](https://denzasikora-lab.github.io/ml-lineage-guardian/) loads, `/health.json` returns `status: ok`, and the interactive scan works.

Detailed operational and verification instructions are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). No platform credentials or private deployment URL are committed to this repository.

## Submission checklist

The required artifacts and the items that require GitHub-side verification are recorded in [docs/SUBMISSION-CHECKLIST.md](docs/SUBMISSION-CHECKLIST.md). Before final submission, verify the repository visibility, GitHub’s detected **Apache-2.0** license label, and the deployed Pages URL from a logged-out browser.

## License

Copyright 2026 denzasikora-lab. Licensed under the [Apache License 2.0](LICENSE).
