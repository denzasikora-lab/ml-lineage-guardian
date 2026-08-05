const change = {
  source_asset: "warehouse.prod.orders_raw",
  previous_column: "customer_tenure_days",
  replacement_column: "tenure_days",
  change_type: "column_renamed",
  compatibility_alias_present: false,
};

const criticalFinding = {
  finding_id: "C-01",
  severity: "critical",
  risk_score: 100,
  what_breaks: [
    { asset: "analytics.customer_360", failure: "SQL references missing customer_tenure_days and the transformation fails." },
    { asset: "ml.churn_features", failure: "The tenure feature cannot be materialized; the feature is null or the job fails." },
    { asset: "ml.churn_v4", failure: "The served model receives a missing or null tenure feature, making predictions unreliable." },
  ],
  remediation: {
    priority: "do_now",
    goal: "Keep customer_tenure_days available until every ML consumer uses tenure_days.",
    migration_sql: "CREATE OR REPLACE VIEW analytics.orders_raw_compat AS\nSELECT\n  order_id,\n  customer_id,\n  tenure_days,\n  tenure_days AS customer_tenure_days\nFROM warehouse.prod.orders_raw;",
    validate_before_removal: [
      "Run the lineage scan again and confirm C-01 is absent.",
      "Compare churn_features tenure values against the baseline for one release window.",
      "Run the churn_v4 feature-contract test before deleting the compatibility alias.",
    ],
  },
};

const safeFinding = {
  finding_id: "S-00",
  severity: "safe",
  risk_score: 0,
  what_breaks: [],
  remediation: { priority: "none", goal: "No column contract changed." },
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
  if (finding.severity === "critical") return "Critical: churn_v4 may receive null tenure values";
  if (finding.severity === "medium") return "Controlled migration: alias protects current consumers";
  return "No breaking lineage changes";
}

function findingCopy(finding) {
  if (finding.severity === "critical") return "The source rename removes a feature that reaches the served churn model through three lineage hops.";
  if (finding.severity === "medium") return "No immediate consumer breakage. Migrate consumers before the compatibility alias is removed.";
  return "All tracked schema contracts match the recorded baseline.";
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

  $("#remediation-title").textContent = "Add a compatibility alias before running the pipeline.";
  $("#remediation-goal").textContent = remediation.goal;
  $("#migration-sql").textContent = remediation.migration_sql;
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
  log("Baseline catalog restored <span class=\"muted\">42 assets · 3 models</span>");
  log("Schema contract is compatible. Choose a change to inspect.", "prompt");
  renderFinding(safeFinding);
}

async function simulateChange() {
  if (state.running) return;
  state.changed = true;
  $("#scenario-name").textContent = "breaking change";
  $("#run-id").textContent = "DIRTY";
  if (apiBase) {
    try { await api("/api/demo/breaking-change", { method: "POST" }); } catch { log("Local API unavailable; using the deterministic scenario.", "warn"); }
  }
  log("Injected migration: <code>customer_tenure_days → tenure_days</code>", "warn");
  log("No compatibility alias found. Inspect impact and remediation next.", "warn");
  renderFinding({ severity: "medium", remediation: { goal: "A potentially breaking rename is ready for impact analysis." }, what_breaks: [] });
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
  log("Comparing the source contract against the baseline snapshot…", "prompt");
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
    log("Breakage confirmed: customer_360 → churn_features → churn_v4", "warn");
    log("Remediation generated: compatibility alias, consumer patch, validation, rollback.", "warn");
    $("#run-id").textContent = "FINDING: C-01";
  } else {
    log("No incompatible changes found. Lineage contracts verified.");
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
