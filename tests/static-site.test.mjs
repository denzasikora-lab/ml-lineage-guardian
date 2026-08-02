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
];

test("build contains the interactive demo and required submission artifacts", async () => {
  await Promise.all(required.map((file) => access(file)));
  const [page, workflow, readme] = await Promise.all([
    readFile("dist/index.html", "utf8"),
    readFile(".github/workflows/deploy-pages.yml", "utf8"),
    readFile("README.md", "utf8"),
  ]);
  assert.match(page, /Run full scan/);
  assert.match(page, /health\.json/);
  assert.match(workflow, /actions\/deploy-pages@v4/);
  assert.match(readme, /tree\/main\/examples/);
});
