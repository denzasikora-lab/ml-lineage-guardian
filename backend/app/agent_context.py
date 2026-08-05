from __future__ import annotations

import os


def agent_context_status(verify_connection: bool = False) -> dict:
    """Verify the official Agent Context Kit is installed and safely configured."""
    result = {
        "package": "datahub-agent-context",
        "mode": "read_only",
        "datahub_url_configured": bool(os.getenv("DATAHUB_GMS_URL")),
        "token_configured": bool(os.getenv("DATAHUB_GMS_TOKEN")),
        "include_mutations": False,
    }
    try:
        from datahub.sdk.main_client import DataHubClient
        from datahub_agent_context.langchain_tools import build_langchain_tools

        result["installed"] = True
        if verify_connection:
            client = DataHubClient.from_env()
            client.test_connection()
            result["read_only_tool_count"] = len(build_langchain_tools(client, include_mutations=False))
            result["connection_verified"] = True
    except Exception as error:  # surfacing configuration state is an API feature
        result["installed"] = False
        result["connection_verified"] = False
        result["detail"] = str(error)
    return result
