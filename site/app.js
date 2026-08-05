const change = {
  source_asset: "payments.prod.authorizations",
  freshness_field: "event_time",
  change_type: "freshness_slo_breach",
  observed_lag_minutes: 132,
  maximum_lag_minutes: 15,
  publish_guardrail_active: false,
};

const criticalFinding = {
  finding_id: "F-01",
  severity: "critical",
  risk_score: 100,
  what_breaks: [
    { asset: "analytics.payment_velocity_15m", failure: "Recent authorizations are absent from 15-minute velocity windows, so the aggregate is stale." },
    { asset: "ml.fraud_velocity_features", failure: "Velocity features undercount current payment activity and no longer represent the live event stream." },
    { asset: "ml.fraud_risk_v2", failure: "The model can miss rapid authorization bursts because it scores with stale velocity features." },
  ],
  remediation: {
    priority: "do_now",
    goal: "Pause stale online-feature publication, rebuild the missing authorization window, then resume only after the watermark meets its SLO.",
    backfill_sql: "BEGIN;\nDELETE FROM analytics.payment_velocity_15m\nWHERE window_start >= TIMESTAMP '2026-08-05 10:00:00+00'\n  AND window_start < TIMESTAMP '2026-08-05 12:12:00+00';\n\nINSERT INTO analytics.payment_velocity_15m (window_start, account_id, authorization_count_15m)\nSELECT\n  date_bin(INTERVAL '15 minutes', event_time, TIMESTAMP '2000-01-01 00:00:00+00') AS window_start,\n  account_id,\n  COUNT(*) AS authorization_count_15m\nFROM payments.prod.authorizations\nWHERE event_time >= TIMESTAMP '2026-08-05 10:00:00+00'\n  AND event_time < TIMESTAMP '2026-08-05 12:12:00+00'\nGROUP BY 1, 2;\nCOMMIT;",
    validate_before_resume: [
      "Confirm the event_time watermark lag is at or below 15 minutes for two consecutive checks.",
      "Recompute the missing 15-minute windows and compare authorization counts with the source event count.",
      "Run the fraud_risk_v2 online/offline velocity-feature parity test before re-enabling online publication.",
    ],
  },
};

const safeFinding = {
  finding_id: "S-00",
  severity: "safe",
  risk_score: 0,
  what_breaks: [],
  remediation: { priority: "none", goal: "The source watermark remains within its freshness SLO." },
};

const params = new URLSearchParams(window.location.search);
const isLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const apiBase = params.get("api") || (isLocal ? `http://${window.location.hostname}:8090` : "");
let state = { changed: false, running: false, scanId: null };
const $ = (selector) => document.querySelector(selector);

const log = (message, tone = "ok") => {
  const line = document.createElement("p");
  const timestamp = state.running ? `00:00:0${Math.min(9, $("#console-log").children.length)}` : "00:00:00";
  line.innerHTML = `<span class="log-time">${timestamp}</span><span class="log-${tone}">${tone === "warn" ? "!" : tone === "prompt" ? "›" : "✓"}</span> ${message}`;
  $("#console-log").append(line);
  $("#console-log").scrollTop = $("#console-log").scrollHeight;
};

async function api(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) throw new Error(`API request failed (${response.status})`);
  return response.json();
}

function findingTitle(finding) {
  if (finding.severity === "critical") return "Critical: fraud_risk_v2 may score with stale velocity features";
  if (finding.severity === "medium") return "Controlled recovery: stale feature publication is paused";
  return "No source freshness SLA breach";
}

function findingCopy(finding) {
  if (finding.severity === "critical") return "The late source feed reaches the served fraud model through three lineage hops.";
  if (finding.severity === "medium") return "No immediate consumer breakage. Backfill the missing window before re-enabling online publication.";
  return "The observed source watermark remains within its recorded freshness SLO.";
}

function renderFinding(finding) {
  const critical = finding.severity === "critical";
  const card = $("#finding-card");
  const badge = $("#severity-badge");
  card.className = `finding-card ${critical ? "critical" : "baseline"}`;
  $("#finding-title").textContent = findingTitle(finding);
  $("#finding-copy").textContent = findingCopy(finding);
  $(".finding-icon").textContent = critical ? "!" : "✓";
  $(".finding-label").textContent = critical ? "Impact finding" : "Baseline verified";
  badge.textContent = finding.severity.toUpperCase();
  badge.className = `severity-badge ${critical ? "critical-badge" : "safe"}`;
  $("#impact-grid").hidden = !critical;
  renderRemediation(finding);
}

function renderRemediation(finding) {
  const panel = $("#remediation-panel");
  const remediation = finding.remediation || {};
  const breaks = finding.what_breaks || [];
  panel.hidden = !breaks.length;
  if (!breaks.length) return;

  $("#remediation-title").textContent = "Pause stale feature publication and backfill the missing window.";
  $("#remediation-goal").textContent = remediation.goal;
  $("#backfill-sql").textContent = remediation.backfill_sql;
  const brokenAssets = $("#broken-assets");
  const validationSteps = $("#validation-steps");
  brokenAssets.replaceChildren(...breaks.map((item) => {
    const node = document.createElement("li");
    const asset = document.createElement("strong");
    asset.textContent = `${item.asset}: `;
    node.append(asset, item.failure);
    return node;
  }));
  validationSteps.replaceChildren(...(remediation.validate_before_resume || []).map((step) => {
    const node = document.createElement("li");
    node.textContent = step;
    return node;
  }));
}

async function resetDemo() {
  state = { changed: false, running: false, scanId: null };
  $("#scenario-name").textContent = "safe baseline";
  $("#run-id").textContent = "READY";
  $("#console-log").replaceChildren();
  const button = $("#run-scan");
  button.disabled = true;
  button.innerHTML = "<span class=\"step-number\">2</span><span><b>Then: show what breaks + the exact fix</b><small>First click button 1 above to create the incident.</small></span>";
  if (apiBase) {
    try { await api("/api/demo/reset", { method: "POST" }); } catch { log("Local API unavailable; continuing with the deterministic demo.", "warn"); }
  }
  log("Baseline source watermark restored <span class=\"muted\">42 assets · 3 models</span>");
  log("Authorization events are within the 15-minute freshness SLO. Choose an incident to inspect.", "prompt");
  renderFinding(safeFinding);
}

async function simulateChange() {
  if (state.running) return;
  state.changed = true;
  $("#scenario-name").textContent = "freshness SLA breach";
  $("#run-id").textContent = "DIRTY";
  const button = $("#run-scan");
  button.disabled = false;
  button.innerHTML = "<span class=\"step-number\">2</span><span><b>Now click: show what breaks + the exact fix</b><small>The incident is ready. This shows the blast radius and recovery plan.</small></span>";
  if (apiBase) {
    try { await api("/api/demo/breaking-change", { method: "POST" }); } catch { log("Local API unavailable; using the deterministic scenario.", "warn"); }
  }
  log("Injected freshness breach: <code>authorizations.event_time</code> is 132 minutes late (SLO: 15 minutes).", "warn");
  log("Online feature publication is still active. Inspect impact and remediation next.", "warn");
  renderFinding({ severity: "medium", remediation: { goal: "A production freshness incident is ready for impact analysis." }, what_breaks: [] });
}

async function runScan() {
  if (state.running) return;
  state.running = true;
  const button = $("#run-scan");
  button.disabled = true;
  button.innerHTML = "<span class=\"scan-icon\">◌</span><span><b>Analyzing the incident…</b><small>Resolving lineage and generating the recovery plan.</small></span>";
  $("#run-id").textContent = "RUNNING";
  log("Resolving lineage graph across transformations, features, and models…", "prompt");
  await new Promise((resolve) => setTimeout(resolve, 450));
  log("Comparing the source watermark against the freshness SLO…", "prompt");
  await new Promise((resolve) => setTimeout(resolve, 520));

  let finding = safeFinding;
  if (state.changed) {
    if (apiBase) {
      try {
        const report = await api("/api/scans", { method: "POST", body: JSON.stringify(change) });
        state.scanId = report.scan_id;
        finding = report.finding;
        log("Production API returned a concrete impact report.");
      } catch {
        finding = criticalFinding;
        log("Local API unavailable; rendering the deterministic impact report.", "warn");
      }
    } else {
      finding = criticalFinding;
    }
    log("Breakage confirmed: payment_velocity_15m → fraud_velocity_features → fraud_risk_v2", "warn");
    log("Remediation generated: publish pause, targeted backfill, validation, rollback.", "warn");
    $("#run-id").textContent = "FINDING: F-01";
  } else {
    log("No freshness breach found. Lineage contracts verified.");
    $("#run-id").textContent = "COMPLETE";
  }
  renderFinding(finding);
  state.running = false;
  button.disabled = false;
  button.innerHTML = "<span class=\"step-number\">2</span><span><b>Analyze this incident again</b><small>Review the same impacts and recovery plan.</small></span>";
}

$("#reset-demo").addEventListener("click", resetDemo);
$("#break-schema").addEventListener("click", simulateChange);
$("#run-scan").addEventListener("click", runScan);

async function refreshHealth() {
  try {
    const health = apiBase ? await api("/health") : await fetch("./health.json").then((response) => response.json());
    const suffix = apiBase ? `API + DataHub Core: ${health.datahub_core?.reachable ? "connected" : "configured"}` : `Demo health: ${health.status}`;
    $("#health-status").innerHTML = `<i></i> <strong>${suffix}</strong>`;
  } catch {
    $("#health-status").textContent = "Demo health unavailable";
  }
}

refreshHealth();
