import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import test from "node:test";

const required = [
  "dist/index.html",
  "dist/styles.css",
  "dist/app.js",
  "dist/health.json",
  "LICENSE",
  "examples/reports/risk-report.json",
  "datahub/README.md",
  "datahub/mcp.client.example.json",
  "datahub/agent_context/lineage_guardian_agent.py",
  "backend/app/main.py",
  "backend/app/risk_engine.py",
  "backend/tests/test_risk_engine.py",
  "compose.yaml",
];

test("build contains the interactive demo and required submission artifacts", async () => {
  await Promise.all(required.map((file) => access(file)));
  const [page, workflow, readme, app, sampleReport] = await Promise.all([
    readFile("dist/index.html", "utf8"),
    readFile(".github/workflows/deploy-pages.yml", "utf8"),
    readFile("README.md", "utf8"),
    readFile("dist/app.js", "utf8"),
    readFile("examples/reports/risk-report.json", "utf8"),
  ]);
  assert.match(page, /Three simple steps/);
  assert.match(page, /What breaks/);
  assert.match(page, /Step 1/);
  assert.match(page, /Step 2/);
  assert.match(page, /Step 3/);
  assert.match(page, /<b>Run the demo<\/b>/);
  assert.match(page, /never connects to DataHub/);
  assert.doesNotMatch(page, /Rename a lineage-critical column/);
  assert.doesNotMatch(page, /Migration SQL/);
  assert.match(page, /health\.json/);
  assert.match(app, /freshness_slo_breach/);
  assert.doesNotMatch(app, /previous_column/);
  assert.match(workflow, /actions\/deploy-pages@v4/);
  assert.match(readme, /tree\/main\/examples/);
  assert.equal(JSON.parse(sampleReport).summary.finding_id, "F-01");
});
