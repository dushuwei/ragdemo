const totalsContainer = document.querySelector("#usage-totals");
const modelRows = document.querySelector("#usage-models");
const dailyRows = document.querySelector("#usage-daily");
const failuresContainer = document.querySelector("#usage-failures");
const refreshButton = document.querySelector("#usage-refresh");

function formatNumber(value) {
  return Number(value || 0).toLocaleString("en-US");
}

function appendCell(row, text) {
  const cell = document.createElement("td");
  cell.textContent = text;
  row.appendChild(cell);
}

function renderTotals(totals) {
  totalsContainer.textContent = "";
  [
    ["Requests", totals.requests],
    ["Success", totals.success_requests],
    ["Failures", totals.failed_requests],
    ["Total tokens", totals.total_tokens],
    ["Prompt tokens", totals.prompt_tokens],
    ["Completion tokens", totals.completion_tokens],
    ["Avg latency", `${formatNumber(totals.avg_latency_ms)} ms`],
  ].forEach(([label, value]) => {
    const item = document.createElement("article");
    item.className = "usage-total";
    const labelNode = document.createElement("span");
    labelNode.textContent = label;
    const valueNode = document.createElement("strong");
    valueNode.textContent = typeof value === "number" ? formatNumber(value) : value;
    item.appendChild(labelNode);
    item.appendChild(valueNode);
    totalsContainer.appendChild(item);
  });
}

function renderModelRows(models) {
  modelRows.textContent = "";
  models.forEach((item) => {
    const row = document.createElement("tr");
    appendCell(row, item.model || "-");
    appendCell(row, item.provider || "-");
    appendCell(row, formatNumber(item.requests));
    appendCell(row, formatNumber(item.total_tokens));
    modelRows.appendChild(row);
  });
}

function renderDailyRows(days) {
  dailyRows.textContent = "";
  days.forEach((item) => {
    const row = document.createElement("tr");
    appendCell(row, item.date || "-");
    appendCell(row, formatNumber(item.requests));
    appendCell(row, formatNumber(item.total_tokens));
    dailyRows.appendChild(row);
  });
}

function renderFailures(failures) {
  failuresContainer.textContent = "";
  if (!failures.length) {
    failuresContainer.textContent = "暂无失败请求";
    return;
  }
  failures.forEach((item) => {
    const node = document.createElement("article");
    node.className = "usage-failure";
    node.textContent = `${item.created_at || "-"} ${item.model || "-"} ${item.status || "-"} ${item.error_message || ""}`;
    failuresContainer.appendChild(node);
  });
}

async function loadUsage() {
  const response = await fetch("/api/usage/summary");
  if (!response.ok) throw new Error("usage request failed");
  const payload = await response.json();
  renderTotals(payload.totals || {});
  renderModelRows(payload.by_model || []);
  renderDailyRows(payload.daily || []);
  renderFailures(payload.recent_failures || []);
}

if (refreshButton) {
  refreshButton.addEventListener("click", () => {
    loadUsage().catch(() => {
      failuresContainer.textContent = "Usage 数据加载失败";
    });
  });
}

loadUsage().catch(() => {
  failuresContainer.textContent = "Usage 数据加载失败";
});
