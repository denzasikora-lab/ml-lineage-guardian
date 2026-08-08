import { useEffect, useRef, useState } from "react";
import { App, Button, Glass, Page } from "konsta/react";
import { demoScenarios, freshnessChange } from "./scenarios.js";

const apiBase = new URLSearchParams(window.location.search).get("api") || (["localhost", "127.0.0.1"].includes(window.location.hostname) ? `http://${window.location.hostname}:8090` : "");
const delay = (milliseconds) => new Promise((resolve) => window.setTimeout(resolve, milliseconds));

function readableCoreStatus(core) {
  if (!core) return "Waiting for local API status";
  return core.reachable ? "Local GMS reachable" : "Configured; GMS not reachable";
}

function readableAgentStatus(agent) {
  if (!agent) return "Waiting for local API status";
  if (!agent.installed) return "Package not available in local API";
  return agent.connection_verified ? `${agent.read_only_tool_count} read-only tools verified` : "Installed; read-only tools configured";
}

function DataHubProof() {
  const [localStatus, setLocalStatus] = useState(null);

  useEffect(() => {
    if (!apiBase) return undefined;
    let cancelled = false;

    async function readStatus() {
      try {
        const response = await fetch(`${apiBase}/api/datahub/status`);
        if (!response.ok) throw new Error("DataHub status API unavailable");
        const status = await response.json();
        if (!cancelled) setLocalStatus(status);
      } catch {
        if (!cancelled) setLocalStatus({ unavailable: true });
      }
    }

    readStatus();
    return () => { cancelled = true; };
  }, []);

  const publicDemo = !apiBase;
  const apiUnavailable = localStatus?.unavailable;
  const coreStatus = publicDemo ? "Public demo: no credentials used" : apiUnavailable ? "Local API unavailable" : readableCoreStatus(localStatus?.core);
  const agentStatus = publicDemo ? "Public demo: no agent call made" : apiUnavailable ? "Local API unavailable" : readableAgentStatus(localStatus?.agent_context_kit);

  return (
    <Glass className="liquid-glass datahub-proof" aria-label="What happens under the hood">
      <div className="datahub-proof-heading">
        <p className="konsta-kicker">DataHub integration · visible by design</p>
        <h3>What happens under the hood</h3>
        <p>The public page replays synthetic evidence without credentials. Local production mode uses the same UI alongside the configured DataHub integration.</p>
      </div>
      <div className="datahub-proof-grid">
        <article><b>01</b><h4>DataHub OSS / Core</h4><p>Supplies the end-to-end lineage graph and metadata system of record.</p><small>{coreStatus}</small></article>
        <article><b>02</b><h4>DataHub MCP Server</h4><p>Gives agents structured schemas, owners, dependencies, and downstream ML assets.</p><small>Configured locally; static Pages never invokes MCP</small></article>
        <article><b>03</b><h4>Agent Context Kit</h4><p>Exposes that context to Guardian through read-only agent tools.</p><small>{agentStatus}</small></article>
        <article><b>04</b><h4>Human-approved write-back</h4><p>Guardian prepares a reviewable payload; live catalog mutation needs approval.</p><small>Dry run by default · live writes disabled</small></article>
      </div>
      <p className="datahub-proof-note">{publicDemo ? "Truthful public mode: deterministic browser fixtures only — no DataHub connection is claimed." : "Truthful local mode: status above is read from the Guardian API; MCP is shown as configured until a client verifies a real query."}</p>
    </Glass>
  );
}

function apiResult(scenario, finding) {
  if (!finding) return scenario;
  return {
    ...scenario,
    riskScore: finding.risk_score,
    severity: finding.severity || scenario.severity,
    impact: finding.what_breaks.map((item) => [item.asset, item.failure]),
    remediation: finding.remediation.goal,
    recoveryArtifact: finding.remediation.backfill_sql,
    validation: finding.remediation.validate_before_resume,
  };
}

async function loadFreshnessFinding(scenario) {
  if (!apiBase) return scenario;
  try {
    await fetch(`${apiBase}/api/demo/breaking-change`, { method: "POST" });
    const response = await fetch(`${apiBase}/api/scans`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(freshnessChange) });
    if (!response.ok) throw new Error("Scan API unavailable");
    return apiResult(scenario, (await response.json()).finding);
  } catch {
    return scenario;
  }
}

function ScenarioVisual({ scenario }) {
  if (scenario.visual === "parity") return <div className="scenario-compare"><div><small>OFFLINE</small><strong>18</strong></div><span>≠</span><div className="danger"><small>ONLINE</small><strong>7</strong></div></div>;
  if (scenario.visual === "duplicate") return <div className="duplicate-visual"><div className="event-bar expected"><span>124 unique</span></div><div className="event-bar replay"><span>+124 replayed</span></div><p>248 observed events — one window processed twice.</p></div>;
  if (scenario.visual === "backfill") return <div className="backfill-visual"><div className="backfill-times"><span>10:00</span><span>11:17</span><span>12:00</span></div><div className="backfill-rail"><i /><b /></div><p><strong>Completed</strong> 1h 17m <span>·</span> <em>43 min missing</em></p></div>;
  if (scenario.visual === "timeline") return <div className="event-timeline"><span>10:01</span><span>10:04</span><span>10:09</span><strong>09:57<br /><small>late</small></strong></div>;
  if (scenario.visual === "lineage-mismatch") return <div className="lineage-mismatch"><div><small>PIPELINE</small><strong>fraud_risk_v3</strong></div><span>≠</span><div className="danger"><small>CATALOG</small><strong>fraud_risk_v2</strong></div></div>;
  return <div className="freshness-visual"><strong>132 min</strong><span>observed source lag</span><i /><b>15 min allowed</b></div>;
}

function ScenarioSection({ scenario }) {
  const [lines, setLines] = useState([]);
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const consoleRef = useRef(null);

  useEffect(() => {
    if (consoleRef.current) consoleRef.current.scrollTop = consoleRef.current.scrollHeight;
  }, [lines]);

  async function runScenario() {
    if (running) return;
    setRunning(true);
    setResult(null);
    setLines([]);
    for (const line of scenario.consoleSteps) {
      await delay(240);
      setLines((current) => [...current, line]);
    }
    setResult(scenario.id === "freshness-slo-breach" ? await loadFreshnessFinding(scenario) : scenario);
    setRunning(false);
  }

  const display = result || scenario;
  return (
    <section className="scenario-section" id={scenario.id} aria-labelledby={`${scenario.id}-title`}>
      <Glass className="liquid-glass scenario-shell">
        <header className="scenario-header">
          <div><p className="konsta-kicker">Scenario {scenario.number} · synthetic incident</p><h2 id={`${scenario.id}-title`}>{scenario.title}</h2><p>{scenario.description}</p></div>
          <div className="scenario-action"><span className={`scenario-risk ${scenario.severity}`}>RISK {scenario.riskScore}/100</span><Button large raised className="konsta-run-button" onClick={runScenario} disabled={running}>{running ? "Executing incident…" : "Run scenario"}</Button></div>
        </header>
        <div className="scenario-workspace">
          <div className="scenario-evidence"><div className="scenario-metrics">{scenario.metrics.map((metric) => <div className={metric.tone || ""} key={metric.label}><small>{metric.label}</small><strong>{metric.value}</strong></div>)}</div><ScenarioVisual scenario={scenario} /><div className="scenario-lineage">{scenario.lineage.map((asset, index) => <span key={asset}>{asset}{index < scenario.lineage.length - 1 && <i>→</i>}</span>)}</div></div>
          <div className="scenario-console"><div className="console-top"><span className="console-dots"><i /><i /><i /></span><span>guardian / incident-runner</span><strong>{running ? "RUNNING" : result ? "READY" : "STANDBY"}</strong></div><div className="scenario-console-body" ref={consoleRef} aria-live="polite">{lines.length ? lines.map((line, index) => <p key={`${line}-${index}`}><span>{String(index + 1).padStart(2, "0")}</span><b>{index === lines.length - 1 && !result ? "›" : "✓"}</b>{line}</p>) : <p className="console-placeholder">Press Run scenario to replay this incident.</p>}</div></div>
        </div>
        {result && <div className="scenario-results"><div><p className="konsta-kicker">What breaks</p><ul>{display.impact.map(([asset, failure]) => <li key={asset}><strong>{asset}</strong><span>{failure}</span></li>)}</ul></div><div><p className="konsta-kicker">Why it breaks</p><p className="result-copy">{display.why}</p><p className="konsta-kicker remediation-label">Recommended remediation</p><p className="result-copy"><strong>{display.remediation}</strong></p>{display.recoveryArtifact && <pre className="recovery-artifact">{display.recoveryArtifact}</pre>}</div><div><p className="konsta-kicker">Resume only when</p><ol>{display.validation.map((item) => <li key={item}>{item}</li>)}</ol></div></div>}
      </Glass>
    </section>
  );
}

export function KonstaDemo() {
  return <App theme="ios" dark><Page className="konsta-demo-page"><Glass className="liquid-glass konsta-demo-intro"><p className="konsta-kicker">Interactive ML incident story · six deterministic scenarios</p><h2>Run an incident. Watch the evidence. Ship the fix.</h2><p>Each scenario is synthetic and browser-based on GitHub Pages. The first scenario can additionally call the local Guardian API; the other five deliberately need no credentials, services, or DataHub connection.</p><div className="demo-scroll-cue"><span>01 Freshness</span><span>02 Desync</span><span>03 Replay</span><span>04 Backfill</span><span>05 Late event</span><span>06 Lineage</span></div></Glass><DataHubProof /><div className="scenario-stack">{demoScenarios.map((scenario) => <ScenarioSection key={scenario.id} scenario={scenario} />)}</div></Page></App>;
}
