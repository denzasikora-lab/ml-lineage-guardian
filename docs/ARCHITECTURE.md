# Architecture

## Current demo

The public demo is a static GitHub Pages application. `site/konsta-demo.jsx` owns one deterministic action: run a source-freshness incident, resolve its three downstream assets, and render the recovery plan. It uses Konsta UI's React iOS components with a liquid-glass presentation, reads the static `health.json` contract, and renders the same named artifacts that are checked into `examples/`. Nothing is submitted to a server and no customer data is accepted.

| Surface | Responsibility | Public contract |
| --- | --- | --- |
| `site/index.html` + `site/main.jsx` | Accessible landing page and React mount point | `GET /` |
| `site/konsta-demo.jsx` | One-button incident simulation and result rendering | Browser-only actions |
| `site/public/health.json` | Deployable static health document | `GET /health.json` |
| `examples/` | Reviewable outputs for finding F-01 | Versioned repository files |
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
| `GET /health` | Liveness plus current DataHub Core reachability |
| `POST /api/demo/reset` | Restore the fixture baseline |
| `POST /api/demo/breaking-change` | Apply deterministic source freshness breach |
| `POST /api/scans` | Start a full scan and return a scan identifier |
| `GET /api/scans/{id}` | Return status, findings, lineage paths, and remediation links |
| `POST /api/writeback` | Serialize a dry-run GitHub or DataHub write-back payload |

The static demo makes no claim that these API endpoints currently exist. It proves the flow and preserves all expected response material under `examples/`.

## Risk semantics

Finding severity combines source freshness breach, lineage-hop count, served-model exposure, and confidence in catalog resolution. Finding `F-01` is critical because payment authorizations are 132 minutes late against a 15-minute SLO, the stale window reaches a feature group, and the path ends in a served fraud model.

The sample report uses the following deterministic score:

`risk_score = freshness_slo_breach (45) + served_model (30) + downstream_assets (15) + high_confidence (10) = 100`
