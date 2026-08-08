import assert from "node:assert/strict";
import { access, readdir, readFile } from "node:fs/promises";
import test from "node:test";

const required = [
  "dist/index.html",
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
  "site/konsta-demo.jsx",
  "site/scenarios.js",
];

test("build contains the interactive demo and required submission artifacts", async () => {
  await Promise.all(required.map((file) => access(file)));
  const [page, workflow, readme, konstaDemo, scenarios, sampleReport] = await Promise.all([
    readFile("dist/index.html", "utf8"),
    readFile(".github/workflows/deploy-pages.yml", "utf8"),
    readFile("README.md", "utf8"),
    readFile("site/konsta-demo.jsx", "utf8"),
    readFile("site/scenarios.js", "utf8"),
    readFile("examples/reports/risk-report.json", "utf8"),
  ]);
  const assets = await readdir("dist/assets");
  assert.ok(assets.some((file) => file.endsWith(".css")), "Vite should emit the stylesheet bundle");
  assert.ok(assets.some((file) => file.endsWith(".js")), "Vite should emit the interactive JavaScript bundle");
  const bundle = await readFile(`dist/assets/${assets.find((file) => file.endsWith(".js"))}`, "utf8");
  assert.match(page, /konsta-demo-root/);
  assert.match(page, /\/ml-lineage-guardian\/assets\//);
  assert.doesNotMatch(page, /Rename a lineage-critical column/);
  assert.doesNotMatch(page, /Migration SQL/);
  assert.match(page, /health\.json/);
  assert.match(konstaDemo, /from "konsta\/react"/);
  assert.match(konstaDemo, /<App theme="ios" dark>/);
  assert.match(konstaDemo, /<Glass/);
  assert.match(konstaDemo, /What happens under the hood/);
  assert.match(konstaDemo, /DataHub OSS \/ Core/);
  assert.match(konstaDemo, /DataHub MCP Server/);
  assert.match(konstaDemo, /Agent Context Kit/);
  assert.match(konstaDemo, /\/api\/datahub\/status/);
  assert.match(konstaDemo, /no DataHub connection is claimed/);
  assert.match(scenarios, /freshness_slo_breach/);
  assert.match(konstaDemo, /Run scenario/);
  assert.match(konstaDemo, /ScenarioSection/);
  for (const scenarioId of ["freshness-slo-breach", "online-offline-feature-desync", "duplicate-event-replay", "partial-backfill-failure", "out-of-order-late-events", "stale-lineage-metadata"]) {
    assert.match(scenarios, new RegExp(scenarioId));
    assert.match(bundle, new RegExp(scenarioId));
  }
  assert.doesNotMatch(konstaDemo, /previous_column/);
  assert.doesNotMatch(readme, /Simulate late source feed/);
  assert.doesNotMatch(readme, /Show impact and fix/);
  assert.match(workflow, /actions\/deploy-pages@v4/);
  assert.match(readme, /tree\/main\/examples/);
  assert.equal(JSON.parse(sampleReport).summary.finding_id, "F-01");
});
