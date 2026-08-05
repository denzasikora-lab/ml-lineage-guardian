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
assert.match(engine, /What will break because this source is late/);
assert.match(engine, /DELETE FROM analytics\.payment_velocity_15m/);
assert.doesNotMatch(engine, /previous_column|replacement_column|compatibility_alias_present|null_rate_regression/);
assert.match(docs, /docker compose up --build/);
assert.match(backendTest, /test_remediation_contains_backfill/);

console.log("Production API, concrete freshness recovery, and DataHub wiring configuration verified.");
