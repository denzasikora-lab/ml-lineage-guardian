# DataHub integration

This directory provides the required DataHub OSS/Core, MCP, and Agent Context Kit integration surface. It does not commit any token, personal access credential, or environment-specific endpoint.

## 1. Start DataHub OSS / Core Platform

Prerequisites: Docker Desktop with at least 8 GB RAM available and Python 3.10+.

```bash
cd datahub
python3 -m venv .venv
. .venv/bin/activate
make install
make core-up
```

`datahub docker quickstart` starts the official local DataHub stack. Its UI is available at `http://localhost:9002`; GMS listens on `http://localhost:8080`. Create a least-privilege service-account or personal access token in DataHub, then copy `.env.example` to `.env` and set `DATAHUB_GMS_TOKEN` locally.

## 2. Configure the DataHub MCP Server

Install [`uv`](https://docs.astral.sh/uv/) and copy `mcp.client.example.json` into your MCP-capable client’s configuration. Replace the token placeholder through that client’s secret store, not by committing a modified JSON file.

The official self-hosted command is:

```bash
uvx mcp-server-datahub@latest
```

It reads `DATAHUB_GMS_URL` and `DATAHUB_GMS_TOKEN`. The server lets an AI agent search the catalog, inspect schema and ownership, and traverse upstream or downstream lineage.

## 3. Run Agent Context Kit validation

With the virtual environment active and `.env` values exported:

```bash
set -a
. .env
set +a
python agent_context/lineage_guardian_agent.py
```

The example imports DataHub’s official `DataHubClient` and `datahub-agent-context[langchain]`, checks connectivity, and returns only read-only tools. It is intentionally safe for development: `include_mutations=False` prevents catalog modifications.

## References

- [DataHub Core quickstart](https://docs.datahub.com/)
- [DataHub MCP Server](https://docs.datahub.com/docs/features/feature-guides/mcp/)
- [DataHub Agent Context Kit](https://docs.datahub.com/docs/dev-guides/agent-context/agent-context)
- [Agent Context Kit LangChain integration](https://docs.datahub.com/docs/dev-guides/agent-context/langchain)
