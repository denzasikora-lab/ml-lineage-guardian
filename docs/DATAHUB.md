# DataHub OSS, MCP, and Agent Context Kit

ML Lineage Guardian treats DataHub as the metadata and lineage system of record. The application’s existing deterministic example payloads show the shape of a DataHub write-back; the files in [`datahub/`](../datahub/) add a runnable local integration path.

## Included components

| Required component | Repository implementation | Safety default |
| --- | --- | --- |
| DataHub OSS / Core Platform | Official `datahub docker quickstart` launcher via `datahub/Makefile` | Not started automatically; Docker images are downloaded only when an operator runs `make core-up` |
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

The static GitHub Pages site continues to run without credentials. When an operator supplies a Core URL and token locally, the MCP server and Agent Context Kit can retrieve real metadata and lineage instead of the checked-in demo fixtures.

## Verification

Run `npm test` from the repository root. In addition to the site build it validates the presence and safe defaults of the DataHub configuration. A real connection requires the operator to start Core and provide a token, then run `python datahub/agent_context/lineage_guardian_agent.py` as described in [`datahub/README.md`](../datahub/README.md).
