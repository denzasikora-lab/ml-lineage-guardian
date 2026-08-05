const change = {
  source_asset: "payments.prod.transaction_events",
  field_name: "account_age_days",
  change_type: "null_rate_regression",
  baseline_null_rate: 0,
  observed_null_rate: 0.18,
  maximum_null_rate: 0.001,
  guardrail_present: false,
};

const criticalFinding = {
  finding_id: "Q-01",
  severity: "critical",
  risk_score: 100,
  what_breaks: [
    { asset: "analytics.payment_risk_events", failure: "Derived account-age segments become null, corrupting the risk-event contract." },
    { asset: "ml.fraud_features", failure: "The account-age feature loses its non-null guarantee and can materialize incomplete vectors." },
    { asset: "ml.fraud_risk_v2", failure: "The served model receives a feature distribution it was not trained for, making fraud scores unreliable." },
  ],
  remediation: {
    priority: "do_now",
    goal: "Keep account_age_days populated for fraud features while the upstream null-rate regression is repaired.",
    guardrail_sql: "CREATE OR REPLACE VIEW analytics.payment_risk_events_guarded AS\nSELECT\n  transaction_id,\n  account_id,\n  COALESCE(account_age_days, 365) AS account_age_days,\n  CASE WHEN account_age_days IS NULL THEN TRUE ELSE FALSE END AS account_age_days_imputed\nFROM payments.prod.transaction_events;",
    validate_before_removal: [
      "Confirm account_age_days stays below the 0.1% null-rate SLO for one release window.",
      "Compare fraud feature distributions for imputed and non-imputed records against the training baseline.",
      "Run the fraud_risk_v2 feature-contract test and watch the imputation rate before removing the guardrail.",
    ],
  },
};

const safeFinding = {
  finding_id: "S-00",
  severity: "safe",
  risk_score: 0,
  what_breaks: [],
  remediation: { priority: "none", goal: "The source null rate remains within its contract." },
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
  if (finding.severity === "critical") return "Critical: fraud_risk_v2 may score with missing account-age values";
  if (finding.severity === "medium") return "Controlled recovery: the feature guardrail is active";
  return "No data-quality SLA breach";
}

function findingCopy(finding) {
  if (finding.severity === "critical") return "The source null-rate regression reaches the served fraud model through three lineage hops.";
  if (finding.severity === "medium") return "No immediate consumer breakage. Repair the source before removing the feature guardrail.";
  return "The observed source null rate remains within its recorded contract.";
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

  $("#remediation-title").textContent = "Ship a guarded feature view before the next scoring run.";
  $("#remediation-goal").textContent = remediation.goal;
  $("#guardrail-sql").textContent = remediation.guardrail_sql;
  const brokenAssets = $("#broken-assets");
  const validationSteps = $("#validation-steps");
  brokenAssets.replaceChildren(...breaks.map((item) => {
    const node = document.createElement("li");
    const asset = document.createElement("strong");
    asset.textContent = `${item.asset}: `;
    node.append(asset, item.failure);
    return node;
  }));
  validationSteps.replaceChildren(...(remediation.validate_before_removal || []).map((step) => {
    const node = document.createElement("li");
    node.textContent = step;
    return node;
  }));
}

async function resetDemo() {
  state = { changed: false, running: false, scanId: null };
  $("#scenario-name").textContent = "baseline";
  $("#run-id").textContent = "READY";
  $("#console-log").replaceChildren();
  if (apiBase) {
    try { await api("/api/demo/reset", { method: "POST" }); } catch { log("Local API unavailable; continuing with the deterministic demo.", "warn"); }
  }
  log("Baseline quality contract restored <span class=\"muted\">42 assets · 3 models</span>");
  log("account_age_days null rate is within the 0.1% SLO. Choose a regression to inspect.", "prompt");
  renderFinding(safeFinding);
}

async function simulateChange() {
  if (state.running) return;
  state.changed = true;
  $("#scenario-name").textContent = "null-rate regression";
  $("#run-id").textContent = "DIRTY";
  if (apiBase) {
    try { await api("/api/demo/breaking-change", { method: "POST" }); } catch { log("Local API unavailable; using the deterministic scenario.", "warn"); }
  }
  log("Injected quality regression: <code>account_age_days</code> is now 18% null (SLO: 0.1%).", "warn");
  log("No feature guardrail is active. Inspect impact and remediation next.", "warn");
  renderFinding({ severity: "medium", remediation: { goal: "A production null-rate breach is ready for impact analysis." }, what_breaks: [] });
}

async function runScan() {
  if (state.running) return;
  state.running = true;
  const button = $("#run-scan");
  button.disabled = true;
  button.innerHTML = "<span class=\"scan-icon\">◌</span> Mapping breakage…";
  $("#run-id").textContent = "RUNNING";
  log("Resolving lineage graph across transformations, features, and models…", "prompt");
  await new Promise((resolve) => setTimeout(resolve, 450));
  log("Comparing observed null rate against the source quality contract…", "prompt");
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
    log("Breakage confirmed: payment_risk_events → fraud_features → fraud_risk_v2", "warn");
    log("Remediation generated: guarded view, missingness flag, validation, rollback.", "warn");
    $("#run-id").textContent = "FINDING: Q-01";
  } else {
    log("No data-quality breach found. Lineage contracts verified.");
    $("#run-id").textContent = "COMPLETE";
  }
  renderFinding(finding);
  state.running = false;
  button.disabled = false;
  button.innerHTML = "<span class=\"scan-icon\">✦</span> Show impact and fix";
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
