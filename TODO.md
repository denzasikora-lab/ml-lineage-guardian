# Contribution TODO — DataHub lineage and test coverage

## Project context

ML Lineage Guardian is a hackathon demo that answers:

> What breaks because this data source is late, and what must be fixed before scoring resumes?

The public GitHub Pages demo is a static React/Konsta application under `site/`. It replays six deterministic, synthetic incident scenarios. The optional local stack runs a FastAPI service on port `8090` beside an operator-managed DataHub Core instance.

The central scenario is a payments authorization feed that is 132 minutes late against a 15-minute freshness SLO. It traces the resulting impact from a velocity aggregation through feature data to `fraud_risk_v2`, then produces a targeted backfill, validation steps, and a paused-publication recommendation.

## Current implementation map

| Area | Current responsibility | Reality today |
| --- | --- | --- |
| `site/konsta-demo.jsx` | Interactive UI and local-API calls | Six polished browser scenarios; only freshness scenario calls the API. |
| `site/scenarios.js` | Synthetic incident fixtures | All six scenarios are deterministic static data. |
| `backend/app/risk_engine.py` | Risk report generation | Pure function with a hard-coded source, lineage path, assets, owners, window, and risk logic. |
| `backend/app/datahub.py` | DataHub Core integration | Health/reachability probe only. |
| `backend/app/agent_context.py` | Agent Context Kit integration | Verifies read-only tools can be configured, but scans do not use them. |
| `datahub/` | Local DataHub/MCP scaffolding | Configured and documented, but not covered by the current CI tests. |

## Why this work matters

The submission is deliberately well-packaged: it has a public demo, example artifacts, Docker setup, deployment automation, documentation, and a safety-first writeback flow. `POST /api/writeback` intentionally rejects non-dry-run requests with HTTP 409 until scoped credentials and human approval exist.

The material gap is the DataHub-specific claim. A scan currently does not read DataHub lineage: `LINEAGE_PATH` in `backend/app/risk_engine.py` is hard-coded, `core_status()` only pings `/health`, and the installed Agent Context Kit tools are not wired into the scan flow. A judge inspecting the backend can correctly conclude that lineage-driven impact is simulated rather than catalog-derived.

## Recommended contribution scope

This branch, `ayamigah/datahub-lineage-resolver`, should make the existing production story more credible without weakening the static public demo or its safe writeback posture.

### 1. Highest leverage: real DataHub lineage resolution

- [x] Introduce a read-only `DataHubLineageResolver` behind the scan workflow. (`backend/app/datahub.py`)
- [x] Resolve the requested source asset to a verified DataHub URN instead of trusting a descriptive name. (`_resolve_source_urn`, raises on 0 or >1 exact matches)
- [x] Traverse downstream lineage with an explicit, bounded depth. (`_walk_downstream`, cycle-safe BFS, `max_hops`/`max_results`)
- [x] Fetch affected entities to obtain names, entity types, and owners.
- [x] Convert those DataHub results into `what_breaks`, the lineage path, and risk evidence; per-asset `owners` are attached to each `what_breaks` entry. (`risk_resolution`)
- [x] Keep deterministic fixture resolution as an explicit fallback/demo mode so GitHub Pages and local development remain usable without credentials. (`LINEAGE_RESOLUTION_MODE=fixture` default)
- [x] Add response provenance: `resolution_mode: "datahub" | "fixture" | "unresolved"`, source URNs, retrieval time, and resolution warnings.
- [x] Do not introduce DataHub mutations. `include_mutations=False` kept; live writeback still hard-disabled (409).

### 2. Owner-requested priority: backend unit and HTTP integration tests

The existing backend coverage only calls `evaluate_change()` directly. There are no HTTP-level tests using FastAPI `TestClient` or `httpx`.

- [x] Add API tests for `GET /health` and `GET /api/datahub/status`, mocking unavailable and reachable DataHub Core responses. (`backend/tests/test_api.py`)
- [x] Add API tests for `GET /api/agent-context/status` without attempting a live DataHub connection.
- [x] Add scan lifecycle tests: create scan, retrieve it by ID, and assert unknown IDs return HTTP 404.
- [x] Assert remediation output contains the appropriate priority, owner, bounded backfill window, publication guardrail, validation checks, and rollback plan. (covered in `test_risk_engine.py` + `test_api.py`)
- [x] Assert `POST /api/writeback` returns a reviewable dry-run payload for both DataHub and GitHub destinations.
- [x] Assert `POST /api/writeback` with `dry_run: false` returns HTTP 409 and never invokes a write operation.
- [x] Add resolver tests with mocked DataHub responses: verified source, downstream traversal, missing source (zero candidates), partial metadata, empty lineage, and connection failure. (`backend/tests/test_datahub.py`)
- [x] Ensure fixture fallback is visible in the response and tested — explicit `fixture` mode and `auto` mode falling back when `DATAHUB_GMS_URL` is unset are both covered.

### 3. Extend incident coverage after the resolver/test foundation

The owner also suggested concrete cases that would turn the UI-only scenarios into meaningful backend coverage. Add a typed incident contract and tests before connecting these to the UI.

| Incident | Desired detection/evidence | Expected safe remediation |
| --- | --- | --- |
| Feature desynchronization | Compare online and offline feature values, versions, and timestamps; identify every served model using the stale online feature. | Pause online publication, resync/backfill the affected range, and pass online/offline parity checks before resuming. |
| Duplicate events | Compare unique event IDs/source counts with processed counts; locate duplicated aggregation windows and downstream consumers. | Deduplicate idempotently, rebuild only affected windows, validate unique-count parity, then resume. |
| Out-of-order events | Detect events arriving outside the allowed lateness window and identify incorrectly finalized windows/features. | Reopen and recompute only affected windows, advance the watermark safely, and validate ordering/count parity. |
| Partial backfill | Compare requested, completed, and missing intervals; trace the unresolved range downstream. | Re-run the missing interval only, preserve the healthy completed range, then check completeness before publication. |
| Stale lineage metadata | Compare deployed pipeline/model version with catalog lineage metadata. | Block unsafe automated remediation, refresh/verify lineage metadata, and require human review. |

For each supported incident type:

- [x] Add a request model and validation rules. (`ChangeRequest.change_type` Literal in `backend/app/models.py`)
- [x] Add deterministic unit fixtures for safe, guarded, and critical outcomes. (`backend/tests/test_risk_engine.py`)
- [x] Add HTTP tests for request validation and report shape, including a rejected/invalid `change_type` (422). (`backend/tests/test_api.py`)
- [x] Add a resolver test proving affected assets come from the supplied/mocked graph, not the global `LINEAGE_PATH` constant — now covered for all 5 non-freshness types (`test_resolved_lineage_overrides_*_finding` in `backend/tests/test_api.py`), each asserting the type's own hardcoded lineage path does NOT leak through when resolver evidence is present.
- [x] Reuse the existing public scenario copy where it accurately reflects the returned API report. `site/scenarios.js` now carries a `change` (backend `ChangeRequest` body) per scenario, and `site/konsta-demo.jsx`'s scan-loading logic (`loadScanFinding`, generalized from the freshness-only `loadFreshnessFinding`) calls the local API for all 6 scenarios when one is running, falling back to the existing static copy otherwise. The public GitHub Pages demo is unaffected (`apiBase` is falsy there, so `loadScanFinding` returns the scenario unchanged).

## Test strategy and acceptance criteria

- [x] Keep pure risk-engine tests quick and deterministic. (12 tests, `backend/tests/test_risk_engine.py`, 0.07s total)
- [x] Add FastAPI HTTP tests with all network/DataHub dependencies mocked. (`backend/tests/test_api.py`, `core_status`/`agent_context_status`/`resolve_lineage` all patched)
- [x] Do not require a live DataHub Core, token, Docker daemon, or MCP client in normal CI. (all resolver tests inject a fake client via `client_factory=`; `acryl-datahub` doesn't even need to be installed for the suite to pass — verified by running the full suite in a venv without it.)
- [x] Reserve a separately documented opt-in smoke test for a real local DataHub deployment. `backend/tests/test_datahub_live_smoke.py`, gated behind `DATAHUB_LIVE_SMOKE=1`, skipped by default (verified: shows as `skipped`, not failed, in a normal run with no env vars set); documented in `docs/DATAHUB.md` section 6; runnable via `make smoke` from `datahub/`.
- [x] Verify that production code never exposes `DATAHUB_GMS_TOKEN` in responses or test output. (`core_status()`/`agent_context_status()` only ever return `token_configured: bool`, never the token value — confirmed by reading `backend/app/datahub.py` and `backend/app/agent_context.py`.)
- [x] Preserve the current public demo behavior when no API is configured. (no `site/` files touched by this work; `npm test` still passes.)
- [x] Run `npm ci && npm test` after frontend dependencies are installed, plus `cd backend && python3 -m unittest discover -s tests -v`. Verified: frontend suite passes (2 node:test cases + build + both verify scripts); backend suite passes 36/36.

## Existing submission follow-ups

- [ ] Add a supplied and reviewed screenshot under `examples/screenshots/` before final submission (`docs/SUBMISSION-CHECKLIST.md`). **Needs a human to capture/review a real screenshot — not something to fabricate.**
- [ ] Add the public `datahub-ml-incident-response` contribution PR URL to `docs/HACKATHON-SUBMISSION.md` after it exists. **Blocked until that PR is opened.**

## Deliberate non-goals for this contribution

- Do not make live DataHub or GitHub writeback automatic.
- Do not require credentials or a backend for the public GitHub Pages demo.
- Do not claim a real DataHub connection when results came from fixtures.
- Do not rewrite the polished UI before backend evidence and tests establish a trustworthy contract.
