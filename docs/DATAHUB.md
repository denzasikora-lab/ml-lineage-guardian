# DataHub OSS, MCP, and Agent Context Kit

ML Lineage Guardian uses DataHub as the metadata and lineage system of record. The end-to-end graph and the DataHub MCP Server give an agent structured access to schemas, ownership, dependencies, and downstream ML assets—the evidence needed to explain what breaks and what to fix first.

## What is real in each mode

| Mode | What runs | What it does **not** claim |
| --- | --- | --- |
| Public GitHub Pages | Six deterministic browser fixtures and example artifacts | No credentials, DataHub query, MCP query, or catalog write |
| Local production mode | Guardian API, an operator-run DataHub Core, configured MCP client, and read-only Agent Context Kit tools | No automatic DataHub mutation |

The site's **What happens under the hood** panel reflects this distinction. It calls the local status API only when a local API URL is present. MCP remains marked as *configured* until an MCP-capable client performs a real query.

## 1. Start DataHub OSS / Core Platform

Prerequisites: Docker Desktop with at least 8 GB available, Python 3.10+, Node.js 20+, and `uv` for the MCP Server.

```bash
cd datahub
python3 -m venv .venv
. .venv/bin/activate
make install
make core-up
```

Open DataHub at `http://localhost:9002` and confirm GMS responds at `http://localhost:8080/health`. Sign in using the credentials configured for your local DataHub instance, then create a least-privilege personal access token or service-account token. Do not put a UI password or token in source code, MCP JSON, shell history, or Git.

Copy the repository environment template and store the token only in the ignored local file:

```bash
cd ..
cp .env.example .env
```

Set `DATAHUB_GMS_URL=http://host.docker.internal:8080` and `DATAHUB_GMS_TOKEN` in `.env`. `LINEAGE_RESOLUTION_MODE=fixture` keeps the deterministic demo result; set it to `datahub` for strict live resolution, or `auto` to attempt a configured catalog. Then start Guardian:

```bash
docker compose up --build
curl http://localhost:8090/health
curl http://localhost:8090/api/datahub/status
```

`/health` reports the actual Core reachability without returning a token. In `datahub` or configured `auto` mode, `POST /api/scans` verifies the source entity and performs a read-only, downstream, cycle-safe SDK traversal limited to three hops and fifty nodes. Scan provenance explicitly reports `datahub`, `fixture`, or `unresolved`; an ambiguous source, missing lineage, or failed live query is never represented as catalog proof.

## 2. Configure the DataHub MCP Server

Copy [`datahub/mcp.client.example.json`](../datahub/mcp.client.example.json) into the configuration of an MCP-capable client. Keep `DATAHUB_GMS_TOKEN` in that client's secret store and replace the template placeholder locally only. The self-hosted command is:

```bash
uvx mcp-server-datahub@latest
```

With the client connected, have the agent inspect the real catalog in this order:

1. Resolve the source or pipeline to a verified URN; never trust a URN found only in a description.
2. Use `get_lineage` downstream with a bounded depth to obtain the impact graph.
3. Use `get_entities` in batch for schemas, owners, and metadata of the returned assets.
4. Present the lineage path, affected owners, risk evidence, remediation, validation, and rollback to a human.

For CLI alternatives, traversal-depth rules, and column-level paths, use the official DataHub lineage workflow. Do not describe a configured MCP Server as connected until one of these queries completes successfully.

## 3. Validate DataHub Agent Context Kit

Agent Context Kit is configured in [`datahub/agent_context/lineage_guardian_agent.py`](../datahub/agent_context/lineage_guardian_agent.py). It creates official read-only tools with `include_mutations=False`.

With the Core and local token configured:

```bash
cd datahub
. .venv/bin/activate
set -a
. ../.env
set +a
python agent_context/lineage_guardian_agent.py
```

Or confirm the API integration:

```bash
curl http://localhost:8090/api/agent-context/status
curl 'http://localhost:8090/api/agent-context/status?verify_connection=true'
```

The first endpoint confirms installation and the read-only safety setting. The second deliberately attempts a real DataHub connection and returns a verified tool count only when the local URL and token work.

## 4. Run Guardian, then inspect the evidence

Open `http://localhost:5173/ml-lineage-guardian/` after `npm run dev`. The freshness scenario calls the local Guardian API when it is available; the other five scenarios remain deterministic browser fixtures by design. Use [PRODUCTION.md](PRODUCTION.md) for the scan request and expected recovery report.

Before any remediation, inspect the public, synthetic examples:

- [baseline lineage](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/baseline)
- [breaking-change evidence](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/breaking-change)
- [structured risk report](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/reports)
- [generated fixes](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples/generated-fixes)

## 5. Dry-run writeback and human approval

Guardian's `POST /api/writeback` serializes a reviewable payload for a completed scan. The default is `dry_run: true`; it can target the DataHub or GitHub payload shape without altering the destination. Inspect the deterministic [DataHub](https://github.com/denzasikora-lab/ml-lineage-guardian/blob/main/examples/writeback/datahub-writeback-payload.json) and [GitHub](https://github.com/denzasikora-lab/ml-lineage-guardian/blob/main/examples/writeback/github-issue-payload.json) examples first.

Live writeback is intentionally disabled. Sending `dry_run: false` returns HTTP 409, because a production mutation requires all of the following:

1. A scoped service account rather than a shared user token.
2. A reviewed payload with verified asset URNs, owner, scope, and rollback plan.
3. Explicit human approval immediately before the mutation.
4. A post-write re-read of the affected metadata and an audit record.

This prevents an agent from silently changing catalog metadata while still making its recommended fix concrete and reviewable.

## 6. Opt-in live smoke test against a real DataHub Core

Every test in `backend/tests/test_datahub.py` injects a fake DataHub client via `client_factory=`, which is correct for CI: it keeps the suite fast, deterministic, and free of external dependencies. But it also means no test in the default suite ever proves that `DataHubLineageResolver` works against a *real* DataHub SDK client — `client.entities.get`, `client.search.get_urns`, and `client.lineage.get_lineage` calls against an actual GMS.

`backend/tests/test_datahub_live_smoke.py` fills that gap for operators who want that confidence. It is **skipped by default and never runs in CI**: `python -m unittest discover` reports it as `skipped`, not `ok` or `failed`, unless you explicitly opt in. It never imports the DataHub SDK or attempts a network call unless the opt-in environment variable is set.

To run it, first start a local DataHub Core (see section 1, `make core-up`) and confirm GMS is reachable at `http://localhost:8080/health`. Then, from `backend/`:

```bash
cd backend
DATAHUB_LIVE_SMOKE=1 DATAHUB_GMS_URL=http://localhost:8080 DATAHUB_GMS_TOKEN=<token> \
  python -m unittest tests.test_datahub_live_smoke -v
```

Or, from `datahub/`, use the Makefile convenience target (reads `DATAHUB_GMS_URL`/`DATAHUB_GMS_TOKEN` from your shell or `.env`):

```bash
cd datahub
DATAHUB_GMS_URL=http://localhost:8080 DATAHUB_GMS_TOKEN=<token> make smoke
```

Optional environment variables:

- `DATAHUB_SMOKE_SOURCE_ASSET` — the source asset to resolve lineage for, defaulting to `payments.prod.authorizations` to match the rest of the project's fixtures. Point this at whatever real entity exists in your own local catalog.

The smoke test instantiates a real `DataHubLineageResolver()` (no fake client) and calls `.resolve(...)`, then checks `core_status()` against the real GMS URL. It intentionally does not hard-assert a specific outcome: `resolve(...)` may legitimately return `mode="datahub"` or `mode="unresolved"` depending on what actually exists in your catalog, and `core_status()`'s `reachable` field may legitimately be `False` if your Core is briefly down. What the test proves is that the real SDK call path completes without an unhandled exception, and it logs `resolution.warnings` and the `core_status()` provenance so a human can read exactly what happened. Like everything else in this project, it only performs read-only queries — search, entity retrieval, and lineage traversal — never a mutation.

If `DATAHUB_LIVE_SMOKE=1` is set but `DATAHUB_GMS_URL` is not, the test fails immediately with an actionable message rather than hanging or raising an opaque SDK connection error.

## References and verification

- [DataHub Core quickstart](https://docs.datahub.com/)
- [DataHub MCP Server](https://docs.datahub.com/docs/features/feature-guides/mcp/)
- [DataHub Agent Context Kit](https://docs.datahub.com/docs/dev-guides/agent-context/agent-context)
- [Agent Context Kit LangChain integration](https://docs.datahub.com/docs/dev-guides/agent-context/langchain)

Run `npm test` from the repository root for static configuration coverage. Then run the local checks above to verify actual service state.
