"""Read-only DataHub Agent Context Kit tools for ML Lineage Guardian.

Set DATAHUB_GMS_URL and DATAHUB_GMS_TOKEN in the environment before running.
The returned tools can search the catalog and trace lineage, but cannot mutate
DataHub because include_mutations is deliberately false.
"""

from datahub.sdk.main_client import DataHubClient
from datahub_agent_context.langchain_tools import build_langchain_tools


def build_read_only_lineage_tools():
    """Connect to DataHub and expose catalog and lineage tools to an agent."""
    client = DataHubClient.from_env()
    client.test_connection()
    return build_langchain_tools(client, include_mutations=False)


if __name__ == "__main__":
    tools = build_read_only_lineage_tools()
    print(f"DataHub connection verified; {len(tools)} read-only agent tools available.")
