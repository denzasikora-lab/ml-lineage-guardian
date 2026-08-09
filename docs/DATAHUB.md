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

## References and verification

- [DataHub Core quickstart](https://docs.datahub.com/)
- [DataHub MCP Server](https://docs.datahub.com/docs/features/feature-guides/mcp/)
- [DataHub Agent Context Kit](https://docs.datahub.com/docs/dev-guides/agent-context/agent-context)
- [Agent Context Kit LangChain integration](https://docs.datahub.com/docs/dev-guides/agent-context/langchain)

Run `npm test` from the repository root for static configuration coverage. Then run the local checks above to verify actual service state.
