# DataHub OSS, MCP, and Agent Context Kit

ML Lineage Guardian treats DataHub as the metadata and lineage system of record. The production API at port 8090 checks the live DataHub Core health endpoint and exposes Agent Context Kit status; it transforms a contract change into exact breakage and a concrete remediation rather than an approval verdict.

## Included components

| Required component | Repository implementation | Safety default |
| --- | --- | --- |
| DataHub OSS / Core Platform | Existing Docker Core connects to the API through `DATAHUB_GMS_URL`; `datahub/Makefile` remains the reproducible bootstrap path | The API probes GMS health; it does not expose credentials |
| DataHub MCP Server | `datahub/mcp.client.example.json` using `uvx mcp-server-datahub@latest` | Credentials remain local; no token is committed |
| DataHub Agent Context Kit | `datahub/agent_context/lineage_guardian_agent.py` using the official LangChain tools | `include_mutations=False` enforces read-only tools |

## How the pieces connect

```mermaid
flowchart LR
  Core[DataHub Core\nGMS :8080] --> MCP[DataHub MCP Server]
  Core --> ACK[Agent Context Kit]
  MCP --> Agent[AI coding assistant or agent]
  ACK --> Guardian[ML Lineage Guardian risk workflow]
  Guardian --> Core
```

The static GitHub Pages site continues to run without credentials. When an operator starts `docker compose up --build`, the local site uses the API at port 8090, which in turn reports the running Core and Agent Context Kit integration. Configure the MCP client with a local token to let an agent inspect real metadata and lineage.

## Verification

Run `npm test` from the repository root. It validates the site, DataHub configuration, production API configuration, and concrete remediation test fixtures. Then follow [PRODUCTION.md](PRODUCTION.md) to verify the real Docker services.
