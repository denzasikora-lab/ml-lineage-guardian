# Architecture

## Current demo

The public demo is a static GitHub Pages application. `site/app.js` owns a small deterministic state machine: `baseline → breaking-change → scan-result`. It reads the static `health.json` contract and renders the same named artifacts that are checked into `examples/`. Nothing is submitted to a server and no customer data is accepted.

| Surface | Responsibility | Public contract |
| --- | --- | --- |
| `site/index.html` | Accessible landing page and interactive controls | `GET /` |
| `site/app.js` | Demo reset, breaking-change simulation, scan rendering | Browser-only actions |
| `site/health.json` | Deployable static health document | `GET /health.json` |
| `examples/` | Reviewable outputs for finding C-01 | Versioned repository files |
| `.github/workflows/deploy-pages.yml` | Static build and GitHub Pages deploy | Push to `main` |

## Production-ready service shape

The landing page intentionally keeps the demo browser-only. A production deployment separates the system into a public frontend and a backend API without changing the risk artifact format:

```mermaid
flowchart TB
  Browser[Public frontend] --> API[Public scan API]
  Browser --> Health[GET /api/health]
  API --> Catalog[Catalog / DataHub adapter]
  API --> Registry[Feature + model metadata adapters]
  API --> Diff[Schema diff engine]
  Catalog --> Resolver[Lineage resolver]
  Registry --> Resolver
  Diff --> Resolver
  Resolver --> Report[Risk report generator]
  Report --> Remediate[Remediation planner]
  Remediate --> Integrations[GitHub / DataHub write-back adapters]
```

Recommended API surface:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Liveness plus compatible catalog snapshot version |
| `POST /api/demo/reset` | Restore the fixture baseline |
| `POST /api/demo/breaking-change` | Apply deterministic fixture migration |
| `POST /api/scans` | Start a full scan and return a scan identifier |
| `GET /api/scans/{id}` | Return status, findings, lineage paths, and remediation links |
| `POST /api/writeback/github` | Serialize an approved GitHub issue payload |
| `POST /api/writeback/datahub` | Serialize an approved metadata write-back payload |

The static demo makes no claim that these API endpoints currently exist. It proves the flow and preserves all expected response material under `examples/`.

## Risk semantics

Finding severity combines contract compatibility, lineage-hop count, served-model exposure, and confidence in catalog resolution. Finding `C-01` is critical because a non-null feature is renamed with no alias, two transformations use the old field, and the path ends in a served customer-churn model.

The sample report uses the following deterministic score:

`risk_score = contract_break (45) + served_model (30) + downstream_assets (15) + high_confidence (10) = 100`
