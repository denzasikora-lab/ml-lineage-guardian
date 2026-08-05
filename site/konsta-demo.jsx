import { useState } from "react";
import { App, Block, Button, Glass, Page } from "konsta/react";

const change = {
  source_asset: "payments.prod.authorizations",
  freshness_field: "event_time",
  change_type: "freshness_slo_breach",
  observed_lag_minutes: 132,
  maximum_lag_minutes: 15,
  publish_guardrail_active: false,
};

const fallbackFinding = {
  finding_id: "F-01",
  risk_score: 100,
  what_breaks: [
    ["analytics.payment_velocity_15m", "Recent authorizations are absent from 15-minute velocity windows."],
    ["ml.fraud_velocity_features", "Velocity features undercount current payment activity."],
    ["ml.fraud_risk_v2", "The model can miss rapid authorization bursts because it scores stale features."],
  ],
  remediation: {
    backfill_sql: "BEGIN;\nDELETE FROM analytics.payment_velocity_15m\nWHERE window_start >= TIMESTAMP '2026-08-05 10:00:00+00'\n  AND window_start < TIMESTAMP '2026-08-05 12:12:00+00';\n\nINSERT INTO analytics.payment_velocity_15m (window_start, account_id, authorization_count_15m)\nSELECT date_bin(INTERVAL '15 minutes', event_time, TIMESTAMP '2000-01-01 00:00:00+00'), account_id, COUNT(*)\nFROM payments.prod.authorizations\nWHERE event_time >= TIMESTAMP '2026-08-05 10:00:00+00'\n  AND event_time < TIMESTAMP '2026-08-05 12:12:00+00'\nGROUP BY 1, 2;\nCOMMIT;",
    validate_before_resume: [
      "Watermark is at or below 15 minutes twice in succession.",
      "Rebuilt authorization counts match the source event count.",
      "fraud_risk_v2 passes online/offline velocity-feature parity.",
    ],
  },
};

const apiBase = new URLSearchParams(window.location.search).get("api") || (["localhost", "127.0.0.1"].includes(window.location.hostname) ? `http://${window.location.hostname}:8090` : "");

async function scan() {
  if (!apiBase) return fallbackFinding;
  try {
    await fetch(`${apiBase}/api/demo/breaking-change`, { method: "POST" });
    const response = await fetch(`${apiBase}/api/scans`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(change),
    });
    if (!response.ok) throw new Error("Scan API unavailable");
    return (await response.json()).finding;
  } catch {
    return fallbackFinding;
  }
}

function breakageEntries(whatBreaks) {
  return whatBreaks.map((item) => (Array.isArray(item) ? item : [item.asset, item.failure]));
}

export function KonstaDemo() {
  const [status, setStatus] = useState("Ready");
  const [finding, setFinding] = useState(null);
  const [running, setRunning] = useState(false);

  async function runDemo() {
    if (running) return;
    setRunning(true);
    setStatus("Creating the late-data incident and mapping its lineage…");
    const result = await scan();
    setFinding(result);
    setStatus("F-01 found — recovery plan is ready below.");
    setRunning(false);
  }

  return (
    <App theme="ios" dark>
      <Page className="konsta-demo-page">
        <Glass className="liquid-glass konsta-hero-card">
          <p className="konsta-kicker">Konsta UI · iOS theme · Liquid Glass</p>
          <h2>One button. A real incident story.</h2>
          <p>Payment authorizations arrive 132 minutes late instead of within 15 minutes. Run the demo to see what breaks and what the on-call team does next.</p>
          <Button large raised className="konsta-run-button" onClick={runDemo} disabled={running}>
            {running ? "Mapping what breaks…" : "Run the demo"}
          </Button>
          <p className="konsta-truth"><u><strong>Clicking this button creates a deterministic late-data incident, traces its three downstream assets, and shows the exact recovery SQL. On GitHub Pages it stays in the browser; on localhost it also calls Guardian API, which checks DataHub Core health only.</strong></u></p>
          <p className="konsta-status" role="status">{status}</p>
        </Glass>

        <Block strong inset className="liquid-glass konsta-steps">
          <div><b>Step 1</b><span>Press Run the demo.</span></div>
          <div><b>Step 2</b><span>Read what breaks.</span></div>
          <div><b>Step 3</b><span>Copy the recovery plan.</span></div>
        </Block>

        {finding && (
          <>
            <Glass className="liquid-glass konsta-result-card">
              <div className="konsta-finding-top"><span>CRITICAL · {finding.finding_id}</span><strong>Risk score {finding.risk_score}/100</strong></div>
              <h3>What breaks</h3>
              <ul>{breakageEntries(finding.what_breaks).map(([asset, failure]) => <li key={asset}><strong>{asset}</strong><span>{failure}</span></li>)}</ul>
            </Glass>
            <Glass className="liquid-glass konsta-result-card konsta-fix-card">
              <p className="konsta-kicker">Do this first</p>
              <h3>Pause stale publication. Backfill the missing window.</h3>
              <pre>{finding.remediation.backfill_sql}</pre>
              <h4>Resume only when</h4>
              <ol>{finding.remediation.validate_before_resume.map((step) => <li key={step}>{step}</li>)}</ol>
            </Glass>
          </>
        )}
      </Page>
    </App>
  );
}
