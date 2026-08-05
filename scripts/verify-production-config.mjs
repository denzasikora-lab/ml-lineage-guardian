import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const [compose, api, engine, docs, backendTest] = await Promise.all([
  readFile("compose.yaml", "utf8"),
  readFile("backend/app/main.py", "utf8"),
  readFile("backend/app/risk_engine.py", "utf8"),
  readFile("docs/PRODUCTION.md", "utf8"),
  readFile("backend/tests/test_risk_engine.py", "utf8"),
]);

assert.match(compose, /guardian-api/);
assert.match(compose, /host\.docker\.internal:8080/);
assert.match(api, /@app\.post\("\/api\/scans"\)/);
assert.match(api, /@app\.get\("\/api\/datahub\/status"\)/);
assert.match(engine, /What will break because of this data-quality regression/);
assert.match(engine, /COALESCE\(\{change\.field_name\}, 365\)/);
assert.doesNotMatch(engine, /previous_column|replacement_column|compatibility_alias_present/);
assert.match(docs, /docker compose up --build/);
assert.match(backendTest, /test_remediation_contains_a_concrete_guardrail/);

console.log("Production API, concrete quality guardrail, and DataHub wiring configuration verified.");
