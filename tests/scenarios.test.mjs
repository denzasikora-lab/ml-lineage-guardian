import assert from "node:assert/strict";
import test from "node:test";
import { demoScenarios } from "../site/scenarios.js";

const ids = ["freshness-slo-breach", "online-offline-feature-desync", "duplicate-event-replay", "partial-backfill-failure", "out-of-order-late-events", "stale-lineage-metadata"];

test("six deterministic incident scenarios carry complete demo evidence", () => {
  assert.equal(demoScenarios.length, 6);
  assert.deepEqual(demoScenarios.map((scenario) => scenario.id), ids);
  assert.deepEqual(demoScenarios.map((scenario) => scenario.riskScore), [100, 90, 80, 75, 70, 65]);
  for (const scenario of demoScenarios) {
    assert.ok(scenario.metrics.length >= 3, `${scenario.id} needs compact incident metrics`);
    assert.ok(scenario.lineage.length >= 3, `${scenario.id} needs a lineage path`);
    assert.ok(scenario.consoleSteps.length >= 5, `${scenario.id} needs an execution timeline`);
    assert.ok(scenario.impact.length >= 1, `${scenario.id} needs a visible impact`);
    assert.ok(scenario.remediation.length > 20, `${scenario.id} needs remediation`);
    assert.ok(scenario.validation.length >= 2, `${scenario.id} needs resume validation`);
  }
});
