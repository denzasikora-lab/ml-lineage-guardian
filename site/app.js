const baseline = {
  scenario: "baseline",
  title: "No breaking lineage changes",
  copy: "All tracked schema contracts match the recorded baseline.",
};

const breaking = {
  scenario: "breaking change",
  title: "Critical: churn_v4 may receive null tenure values",
  copy: "orders_raw.customer_tenure_days was renamed without a compatible alias. The served churn model is exposed through 3 lineage hops.",
};

let state = { changed: false, running: false };
const $ = (selector) => document.querySelector(selector);
const log = (message, tone = "ok") => {
  const line = document.createElement("p");
  const timestamp = state.running ? "00:00:0" + Math.min(9, $("#console-log").children.length) : "00:00:00";
  line.innerHTML = `<span class="log-time">${timestamp}</span><span class="log-${tone}">${tone === "warn" ? "!" : tone === "prompt" ? "›" : "✓"}</span> ${message}`;
  $("#console-log").append(line);
  $("#console-log").scrollTop = $("#console-log").scrollHeight;
};

function renderFinding(result) {
  const card = $("#finding-card");
  const badge = $("#severity-badge");
  card.className = `finding-card ${state.changed ? "critical" : "baseline"}`;
  $("#finding-title").textContent = result.title;
  $("#finding-copy").textContent = result.copy;
  $(".finding-icon").textContent = state.changed ? "!" : "✓";
  $(".finding-label").textContent = state.changed ? "Risk finding" : "Baseline verified";
  badge.textContent = state.changed ? "CRITICAL" : "SAFE";
  badge.className = `severity-badge ${state.changed ? "critical-badge" : "safe"}`;
  $("#impact-grid").hidden = !state.changed;
}

function resetDemo() {
  state = { changed: false, running: false };
  $("#scenario-name").textContent = "baseline";
  $("#run-id").textContent = "READY";
  $("#console-log").innerHTML = "";
  log("Baseline catalog restored <span class=\"muted\">42 assets · 3 models</span>");
  log("Schema contract is compatible. Awaiting scan.", "prompt");
  renderFinding(baseline);
}

function simulateChange() {
  if (state.running) return;
  state.changed = true;
  $("#scenario-name").textContent = "breaking change";
  $("#run-id").textContent = "DIRTY";
  log("Injected migration: <code>customer_tenure_days → tenure_days</code>", "warn");
  log("Compatibility alias not found. Full scan recommended.", "warn");
  renderFinding({ title: "Schema change staged", copy: "A potentially breaking rename is ready for lineage analysis." });
}

async function runScan() {
  if (state.running) return;
  state.running = true;
  const button = $("#run-scan");
  button.disabled = true;
  button.innerHTML = "<span class=\"scan-icon\">◌</span> Scanning lineage…";
  $("#run-id").textContent = "RUNNING";
  log("Resolving lineage graph across 42 cataloged assets…", "prompt");
  await new Promise((resolve) => setTimeout(resolve, 520));
  log("Comparing source contract against baseline snapshot…", "prompt");
  await new Promise((resolve) => setTimeout(resolve, 620));
  if (state.changed) {
    log("Breaking rename confirmed: <code>customer_tenure_days</code> is missing.", "warn");
    await new Promise((resolve) => setTimeout(resolve, 420));
    log("Blast radius: customer_360 → churn_features → churn_v4", "warn");
    renderFinding(breaking);
    $("#run-id").textContent = "FINDING: C-01";
  } else {
    log("No incompatible changes found. Lineage contracts verified.");
    renderFinding(baseline);
    $("#run-id").textContent = "COMPLETE";
  }
  state.running = false;
  button.disabled = false;
  button.innerHTML = "<span class=\"scan-icon\">✦</span> Run full scan";
}

$("#reset-demo").addEventListener("click", resetDemo);
$("#break-schema").addEventListener("click", simulateChange);
$("#run-scan").addEventListener("click", runScan);

fetch("./health.json")
  .then((response) => response.json())
  .then((health) => {
    $("#health-status").innerHTML = `<i></i> Demo health: <strong>${health.status}</strong>`;
  })
  .catch(() => { $("#health-status").textContent = "Demo health unavailable"; });
