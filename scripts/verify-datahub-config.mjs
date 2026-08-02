import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const [env, mcp, agent, requirements] = await Promise.all([
  readFile("datahub/.env.example", "utf8"),
  readFile("datahub/mcp.client.example.json", "utf8"),
  readFile("datahub/agent_context/lineage_guardian_agent.py", "utf8"),
  readFile("datahub/requirements.txt", "utf8"),
]);

const config = JSON.parse(mcp);
assert.match(env, /^DATAHUB_GMS_URL=http:\/\/localhost:8080$/m);
assert.match(env, /^DATAHUB_GMS_TOKEN=$/m);
assert.equal(config.mcpServers.datahub.command, "uvx");
assert.deepEqual(config.mcpServers.datahub.args, ["mcp-server-datahub@latest"]);
assert.equal(config.mcpServers.datahub.env.DATAHUB_GMS_URL, "http://localhost:8080");
assert.match(agent, /DataHubClient\.from_env\(\)/);
assert.match(agent, /include_mutations=False/);
assert.match(requirements, /acryl-datahub/);
assert.match(requirements, /datahub-agent-context\[langchain\]/);

console.log("DataHub Core, MCP Server, and Agent Context Kit configuration verified.");
