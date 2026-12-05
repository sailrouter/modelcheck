// Model check: CSV export of the scores and data, and the shareable link
// (the selection lives in the address: ?station=&var=&days=&lead=&view=).
// Plain script, loaded before app.js and using its helpers at call time.

"use strict";

// Address parameters for the selection.
const URL_STATION = "station";
const URL_VAR = "var";
const URL_DAYS = "days";
const URL_LEAD = "lead";
const URL_VIEW = "view";
// How long the copy button says "Copied".
const COPIED_MS = 1500;
const CSV_MIME = "text/csv;charset=utf-8";
// Numbers written to CSV keep this many decimals at most.
const CSV_DECIMALS = 4;

// --- Shareable link ----------------------------------------------------------

function readUrlState() {
  // The selection named in the address (values are checked where used).
  const params = new URLSearchParams(location.search);
  return {
    station: params.get(URL_STATION),
    variable: params.get(URL_VAR),
    days: Number(params.get(URL_DAYS)) || null,
    bucket: Number(params.get(URL_LEAD)) || null,
    view: params.get(URL_VIEW),
  };
}

function writeUrlState() {
  // Keep the address in step with the selection, without a new history entry.
  if (!state.station) return;
  const params = new URLSearchParams();
  params.set(URL_STATION, state.station);
  params.set(URL_VAR, state.variable);
  params.set(URL_DAYS, String(state.days));
  params.set(URL_LEAD, String(state.bucket));
  params.set(URL_VIEW, state.view);
  history.replaceState(null, "", `${location.pathname}?${params}`);
}

function onCopyLink() {
  writeUrlState();
  navigator.clipboard.writeText(location.href).then(showCopied, showCopyFailed);
}

function showCopied() {
  el("copy-link").textContent = t("share.copied");
  setTimeout(restoreCopyLabel, COPIED_MS);
}

function showCopyFailed() {
  // The browser refused the clipboard: the address bar holds the link anyway.
  el("copy-link").textContent = t("share.copyFailed");
  setTimeout(restoreCopyLabel, COPIED_MS);
}

function restoreCopyLabel() {
  el("copy-link").textContent = t("share.copy");
}

// --- CSV -------------------------------------------------------------------------

function csvCell(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return String(Number(value.toFixed(CSV_DECIMALS)));
  const text = String(value);
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function csvLine(cells) {
  return cells.map(csvCell).join(",");
}

function download(name, lines) {
  const url = URL.createObjectURL(new Blob([`${lines.join("\n")}\n`], { type: CSV_MIME }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

function fileStem() {
  return `modelcheck_${state.station}_${state.variable}_${state.days}d`;
}

function unitOfScores() {
  return isWind() ? "kn" : currentVar().unit;
}

function scoreHeader() {
  const u = unitOfScores();
  const head = ["lead_from_h", "lead_to_h", "model", "rank", "status", "hours", `mae_${u}`, `mae_ci95_${u}`,
    `bias_${u}`, `bias_ci95_${u}`, `rmse_${u}`, "r", "skill_vs_persistence"];
  return isWind() ? head.concat(["dir_mae_deg", "dir_bias_deg", "gust_mae_kn"]) : head;
}

function scoreLine(bucket, row) {
  const s = row.sci || {};
  const cells = [bucket.lead_from_h, bucket.lead_to_h, row.label, row.rank, row.status, row.n_obs,
    s.mae, s.mae_ci, s.bias, s.bias_ci, s.rmse, s.r, s.skill];
  return csvLine(isWind() ? cells.concat([row.dir_mae_deg, row.dir_bias_deg, row.gust_mae_kn]) : cells);
}

function onCsvScores() {
  // Every lead time's scores, one line per model.
  if (!lastScores) return;
  const lines = [csvLine(scoreHeader())];
  for (const bucket of lastScores.buckets) for (const row of bucket.models) lines.push(scoreLine(bucket, row));
  download(`${fileStem()}_scores.csv`, lines);
}

function onCsvData() {
  // The chosen lead time's hours: measured value and every model's forecast.
  if (!lastSeries) return;
  const models = Object.keys(lastSeries.models);
  const measured = measuredByHour(lastSeries);
  const byModel = models.map(pointsByTime);
  const hours = new Set(measured.keys());
  for (const m of byModel) for (const time of m.keys()) hours.add(time);
  const lines = [csvLine(["time_utc", "measured"].concat(models.map(labelFor)))];
  for (const time of [...hours].sort(numberOrder)) {
    const measuredHour = measured.get(time);
    const cells = [new Date(time * 1000).toISOString(), measuredHour ? measuredHour.value : null];
    for (const m of byModel) cells.push(m.has(time) ? m.get(time) : null);
    lines.push(csvLine(cells));
  }
  download(`${fileStem()}_lead${lastSeries.bucket[0]}-${lastSeries.bucket[1]}h_data.csv`, lines);
}

function pointsByTime(modelId) {
  const out = new Map();
  for (const p of lastSeries.models[modelId]) out.set(p.t, pointValue(p));
  return out;
}

function numberOrder(a, b) {
  return a - b;
}
