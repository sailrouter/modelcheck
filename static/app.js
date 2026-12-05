// Model check page: station map, ranking per lead time, time chart, and the
// local-situation explanation by SR.Intelligence.
// Plain script, no build step and no libraries. Data comes from the same
// password-protected server (the browser resends the credentials).

"use strict";

const API = "api";
// Page languages (SailRouter's five), each named as it is written in itself.
// The texts live in locales/<code>.json; English fills any gap.
const LANGUAGE_NAMES = { en: "English", de: "Deutsch", fr: "Français", it: "Italiano", es: "Español" };
const DEFAULT_LANGUAGE = "en";
const LANG_STORAGE_KEY = "modelcheck.lang";
// Model line colours per theme. They carry no green, which is the measured
// line's colour. Light: Tailwind 500/600s that read on white; dark: their
// 400s that read on slate.
const PALETTE_BRIGHT = ["#3b82f6", "#d97706", "#9333ea", "#e11d48", "#0891b2", "#65a30d",
  "#db2777", "#ea580c", "#4f46e5", "#ca8a04", "#475569", "#c026d3", "#0284c7", "#b45309",
  "#7c3aed", "#be123c"];
const PALETTE_DARK = ["#60a5fa", "#fbbf24", "#c084fc", "#fb7185", "#22d3ee", "#a3e635",
  "#f472b6", "#fb923c", "#818cf8", "#facc15", "#94a3b8", "#e879f9", "#38bdf8", "#f59e0b",
  "#a78bfa", "#fda4af"];
// Theme switch: the class on <html> and the browser storage key (the same
// key is read by the inline script in index.html before the page paints).
const THEME_DARK_CLASS = "dark";
const THEME_STORAGE_KEY = "modelcheck.theme";
// Chart margins in pixels; width and height follow the chart's box (the
// left margin fits a label like "1012 hPa" and, in the scientific view,
// the rotated axis title).
const MARGIN = { left: 76, right: 12, top: 10, bottom: 24 };
// Scientific view: the Okabe-Ito palette (colour-blind safe), without its
// black (the measured line) ; beyond its seven colours the lines turn dashed.
const SCI_PALETTE = ["#E69F00", "#56B4E9", "#009E73", "#D55E00", "#0072B2", "#CC79A7", "#F0E442"];
const SCI_DASHES = ["", "6 3", "2 3"];
// The two views: easy (as it always was) and scientific (statistics, charts,
// method, export); kept per browser and in the shared link.
const VIEW_EASY = "easy";
const VIEW_SCI = "sci";
const VIEW_STORAGE_KEY = "modelcheck.view";
const SCI_CLASS = "sci";
// On #chart-box while an analysis chart is shown (crosshair, no drag hand),
// and the radius of the ring on the point the hover picked.
const ANALYSIS_CLASS = "analysis";
const SCI_MARK_RADIUS_PX = 6;
// Value axis: about this many horizontal lines, at a step of 1, 2 or 5
// times a power of ten. A direction runs 0-360° with a line every 90°.
const Y_TICKS_TARGET = 5;
const NICE_STEPS = [1, 2, 5, 10];
const DIRECTION_MAX_DEG = 360;
const DIRECTION_STEP_DEG = 90;
// Line widths: the measured line stands out; models as in the app's charts (1.5 px).
const OBS_LINE_PX = 2.5;
const MODEL_LINE_PX = 1.5;
// Directions are drawn as dots (a line would jump across north).
const DOT_RADIUS_MODEL_PX = 1.8;
const DOT_RADIUS_OBS_PX = 2.6;
// The quantity shown first; every station has it.
const VAR_WIND = "wind";
// Model groups (server variables.GROUP_*): only atmospheric models get the
// temperature-height note in their tooltip.
const GROUP_ATMOS = "atmos";
// A grid cell closer than this counts as "right at the station".
const CELL_NEAR_KM = 1;
const KIND_DIRECTION = "direction";
// Ranking value columns per quantity (the wind keeps its four). `key` is
// the score field the column sorts by; a bias sorts by its size (closest
// to zero first), whatever its sign. `text` is the column's entry under
// ranking.col in the locale files (name and tooltip).
const HEAD_WIND = [
  { text: "speedError", key: "mae_kn" },
  { text: "windBias", key: "bias_kn", abs: true },
  { text: "directionError", key: "dir_mae_deg" },
  { text: "gustError", key: "gust_mae_kn" }];
const HEAD_SCALAR = [
  { text: "error", key: "mae" },
  { text: "bias", key: "bias", abs: true }];
const HEAD_DIRECTION = [{ text: "angleError", key: "mae" }];
// Scientific view: error and bias with their 95 % interval, RMSE, correlation
// and skill against persistence (keys into the row's `sci` numbers); the wind
// adds its direction and gust errors, a direction has no correlation.
const HEAD_SCI = [
  { text: "sciMae", key: "sci.mae" },
  { text: "sciBias", key: "sci.bias", abs: true },
  { text: "rmse", key: "sci.rmse" },
  { text: "corr", key: "sci.r", desc: true },
  { text: "skill", key: "sci.skill", desc: true }];
const HEAD_SCI_WIND_EXTRA = [
  { text: "directionError", key: "dir_mae_deg" },
  { text: "gustError", key: "gust_mae_kn" }];
const HEAD_SCI_DIRECTION = [
  { text: "sciAngle", key: "sci.mae" },
  { text: "sciTurn", key: "sci.bias", abs: true },
  { text: "rmse", key: "sci.rmse" },
  { text: "skill", key: "sci.skill", desc: true }];
// Columns every quantity has, also sortable (the model sorts by name).
const COL_MODEL = { text: "model", key: "label", byName: true };
const COL_HOURS = { text: "hours", key: "n_obs", desc: true };
const COL_HOURS_SCI = { text: "nHours", key: "n_obs", desc: true };
// Scientific view: the chart card's tabs (time series and the analysis
// charts drawn by science.js); the time series is the only one in the easy view.
const CHART_TAB_TIME = "time";
const CHART_TABS = [CHART_TAB_TIME, "lead", "scatter", "diurnal", "taylor"];
// Scientific numbers: decimals at most, and correlation / skill formats.
const SCI_MAX_DECIMALS = 2;
const CORR_DECIMALS = 2;
// The method box's lines, in order (method.<key> in the locale files).
const METHOD_LINES = ["sources", "matching", "height", "delay", "leadTime", "metrics", "ci", "ranks",
  "skill", "direction", "minHours", "collection"];
// Local situation: the steps shown while SR.Intelligence writes, with when
// each begins (ms after the request). Paced by time: the server answers in
// one go; the first three are its quick preparation, then the model reasons
// until the answer arrives. Checked every EXPLAIN_TICK_MS.
const EXPLAIN_STEPS = [
  { key: "local", atMs: 0 },
  { key: "numbers", atMs: 1200 },
  { key: "calculating", atMs: 2600 },
  { key: "reasoning", atMs: 4500 },
];
const EXPLAIN_TICK_MS = 400;
const EXPLAIN_DONE_MARK = "✓";
// Direction error: the arrow shows which way the forecast direction is off
// on average (clockwise / counter-clockwise); below TURN_MIN_DEG none.
const TURN_RIGHT = "↻";
const TURN_LEFT = "↺";
const TURN_MIN_DEG = 1;
// Header marks of the sorted column.
const SORT_MARK_UP = " ▲";
const SORT_MARK_DOWN = " ▼";
const HOUR_S = 3600;
const DAY_S = 86400;
// Time axis: the first step (seconds) that gives at most MAX_TIME_TICKS lines.
const TIME_TICK_STEPS_S = [3 * HOUR_S, 6 * HOUR_S, 12 * HOUR_S, DAY_S, 2 * DAY_S, 7 * DAY_S];
const MAX_TIME_TICKS = 10;
// Zoom with the mouse wheel: each wheel unit (pixel of deltaY) changes the
// window by this rate, exponentially; the window never gets narrower than
// ZOOM_MIN_SPAN_S. Dragging moves it; a move shorter than DRAG_MIN_PX is a
// plain click.
const WHEEL_ZOOM_RATE = 0.0015;
const ZOOM_MIN_SPAN_S = 3 * HOUR_S;
const DRAG_MIN_PX = 3;
// Hover: a measurement this close to the hour under the cursor is shown;
// the value box sits this far right of the cursor line (left near the edge).
const HOVER_MATCH_S = 20 * 60;
const TIP_OFFSET_PX = 12;
// Station map (Leaflet, OpenStreetMap tiles). The small map zooms close to
// a coastal station and wider round a buoy (its station span says which);
// the large map fits the stations of one region, or all of them.
const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_ATTRIBUTION = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
const TILE_MAX_ZOOM = 18;
const MAP_ZOOM_COAST = 12;
const MAP_ZOOM_WIDE = 7;
const MAP_WIDE_SPAN_DEG = 0.5;
const MAP_FIT_PADDING_PX = 40;
const MAP_REGION_ALL = "All";
// Station markers: one fill colour per kind; tracked stations (collected
// continuously) get a dark ring, the selected one is larger and orange.
const MARKER_FILL = { airport: "#64748b", buoy: "#0891b2", fixed: "#7c3aed", oilrig: "#b45309" };
const MARKER_BASE = { radius: 4, color: "#ffffff", weight: 1, fillOpacity: 0.9 };
const MARKER_TRACKED = { radius: 6, color: "#0f172a", weight: 2, fillOpacity: 0.95 };
const MARKER_SELECTED = { radius: 9, color: "#ffffff", weight: 3, fillColor: "#ea580c", fillOpacity: 1 };
// Station search: results shown at most, and the shortest query searched.
const SEARCH_MAX_RESULTS = 30;
const SEARCH_MIN_CHARS = 2;
// Opened when nothing has been viewed yet.
const DEFAULT_STATION = "LDRI";
// List/chart splitter: the list never gets smaller than SPLIT_MIN_LIST_PX,
// the chart card never smaller than SPLIT_MIN_CHART_PX; arrow keys move
// it by SPLIT_KEY_STEP_PX. The height is kept per browser. The list card's
// minimum leaves room for the value tabs, the column headers and one row.
const SPLIT_MIN_LIST_PX = 130;
const SPLIT_MIN_CHART_PX = 200;
const SPLIT_KEY_STEP_PX = 24;
const SPLIT_STORAGE_KEY = "modelcheck.listHeight";
// Left/right splitter: the left pane (map, local situation) stays between these
// widths and the right pane (list, chart) never narrower than the last.
// The default width (720 px) is --left-w in index.html.
const COL_MIN_LEFT_PX = 260;
const COL_MAX_LEFT_PX = 1100;
const COL_MIN_RIGHT_PX = 480;
// v2: widths saved before the default doubled are not restored.
const COL_STORAGE_KEY = "modelcheck.leftWidth.v2";
// Download progress: asked this often while the server is loading, this
// often when it is idle (a new run every 30 min / 3 h shows up within it).
const STATUS_POLL_BUSY_MS = 1500;
const STATUS_POLL_IDLE_MS = 20000;
// Loading indicator while an answer is on its way: a turning steering
// wheel; it takes the text colour.
const WHEEL_SIZE_PX = 20;
const WHEEL_SPIN_MS = 1800;
// "{loading}" is replaced by the page language's word (wheelSvg()).
const WHEEL_SVG = `<svg class="wheel" width="${WHEEL_SIZE_PX}" height="${WHEEL_SIZE_PX}" viewBox="0 0 24 24"
  fill="none" role="img" aria-label="{loading}" style="animation: sailrouter-wheel-spin ${WHEEL_SPIN_MS}ms linear infinite">
  <circle cx="12" cy="12" r="7" stroke="currentColor" stroke-width="1.6"/>
  <g stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
    <line x1="12" y1="2.5" x2="12" y2="21.5"/><line x1="2.5" y1="12" x2="21.5" y2="12"/>
    <line x1="5.3" y1="5.3" x2="18.7" y2="18.7"/><line x1="18.7" y1="5.3" x2="5.3" y2="18.7"/>
  </g>
  <g fill="currentColor">
    <circle cx="12" cy="2.5" r="1.1"/><circle cx="12" cy="21.5" r="1.1"/>
    <circle cx="2.5" cy="12" r="1.1"/><circle cx="21.5" cy="12" r="1.1"/>
    <circle cx="5.3" cy="5.3" r="1.1"/><circle cx="18.7" cy="18.7" r="1.1"/>
    <circle cx="18.7" cy="5.3" r="1.1"/><circle cx="5.3" cy="18.7" r="1.1"/>
  </g>
  <circle cx="12" cy="12" r="1.8" fill="currentColor"/>
</svg>`;

const state = {
  // Every station, compact {id, name, lat, lon, kind, region}; `tracked`
  // their ids collected continuously, most recently viewed first; `detail`
  // the selected station in full (note, height, models).
  stations: [], tracked: [], regions: [], detail: null,
  // minObs: hours a model needs before it gets a score (server MIN_OBS_FOR_SCORE).
  buckets: [], minObs: 24, station: "", days: 7, bucket: 1,
  // chatAvailable: SR.Intelligence is set up; busy: an explanation is being
  // written; explanation / explainError: its text or what went wrong.
  hidden: new Set(), chatAvailable: false, busy: false, explanation: null, explainError: null,
  // While writing: when the request started and which progress step is drawn.
  explainStartedAt: 0, explainShownStep: -1,
  // The selection (explainKey()) the explanation on screen was written for.
  explainedKey: null,
  // The view (easy / scientific), the chart card's tab, and the method's
  // numbers from the server (/api/stations `method`).
  view: VIEW_EASY, chartTab: CHART_TAB_TIME, method: null,
  // The quantity compared (wind, gust, pressure, wave_height, ...) and every
  // quantity's definition by id {label, unit, kind, decimals, from_zero}.
  variable: VAR_WIND, variables: new Map(),
  // List order: a column key and its direction; key null = the server's
  // ranking (best error first).
  sort: { key: null, desc: false },
  // Station whose description is being written right now, or null.
  describing: null,
  // Where each model is read for the selected station: {station, cells: {model: cell}}.
  modelCells: { station: "", cells: {} },
  // Zoomed time window {from, to} (UNIX s), or null for the whole period.
  zoom: null,
};
const stationsById = new Map();
// The pending status poll (so a new station's load can be shown at once).
let statusTimer = null;
// Bumped whenever the station changes, so a late explanation is dropped.
let explainGeneration = 0;
// `started_at` of the run on screen, and of the run sent to the background.
let currentRun = null;
let dismissedRun = null;
let lastSeries = null;
let lastScores = null;
// Scales of the chart as last drawn (zoom and hover read them), or null.
let lastScale = null;
// Size of the analysis chart as last drawn (its hover reads it), or null
// while the time series is shown.
let sciBox = null;
// While the chart is being dragged: {x, view, moved} from where the drag
// started, else null.
let drag = null;
// The Leaflet map and its station markers by id.
let stationMap = null;
const markers = new Map();
// `finished_at` of the last collector run the page has data from.
let lastFinishedAt = null;
// Top edge of the list (viewport px) while the splitter is dragged, else null.
let splitDrag = null;
// Left edge of the left pane (viewport px) while its splitter is dragged, else null.
let colDrag = null;

// --- Languages ---------------------------------------------------------------

// The page language and its texts; English as the fallback for a missing key.
let lang = DEFAULT_LANGUAGE;
let texts = {};
let fallbackTexts = {};
// Country names in the page language (HR → Croatia, Kroatien, Croatie …).
let countryNames = null;

function chooseLanguage() {
  // The one picked before, else the browser's first supported language.
  const saved = localStorage.getItem(LANG_STORAGE_KEY);
  if (saved && LANGUAGE_NAMES[saved]) return saved;
  for (const tag of navigator.languages || [navigator.language || ""]) {
    const code = String(tag).slice(0, 2).toLowerCase();
    if (LANGUAGE_NAMES[code]) return code;
  }
  return DEFAULT_LANGUAGE;
}

async function loadTexts(code) {
  const resp = await fetch(`locales/${code}.json`, { credentials: "same-origin" });
  if (!resp.ok) throw new Error(`locales/${code}.json: HTTP ${resp.status}`);
  return resp.json();
}

function lookup(tree, key) {
  let node = tree;
  for (const part of key.split(".")) {
    if (node === null || typeof node !== "object" || !(part in node)) return undefined;
    node = node[part];
  }
  return node;
}

function fill(text, params) {
  // "{name}" placeholders replaced by params.name.
  let out = text;
  for (const name of Object.keys(params || {})) out = out.replaceAll(`{${name}}`, String(params[name]));
  return out;
}

function tOr(key, otherwise, params) {
  // The text for `key` in the page language, else English, else `otherwise`.
  let value = lookup(texts, key);
  if (value === undefined) value = lookup(fallbackTexts, key);
  return typeof value === "string" ? fill(value, params) : otherwise;
}

function t(key, params) {
  return tOr(key, key, params);
}

function kindText(kind) {
  return tOr(`kind.${kind}`, kind);
}

function regionText(region) {
  return tOr(`region.${region}`, region);
}

function varText(id, field) {
  // A quantity's label, inline name or description (var.<id>.<field>).
  return tOr(`var.${id}.${field}`, id);
}

function wheelSvg() {
  return WHEEL_SVG.replace("{loading}", esc(t("app.loading")));
}

function applyStaticTexts() {
  // index.html marks its texts with data-i18n (text), -title, -placeholder, -aria.
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for (const node of document.querySelectorAll("[data-i18n-title]")) node.title = t(node.dataset.i18nTitle);
  for (const node of document.querySelectorAll("[data-i18n-placeholder]")) {
    node.placeholder = t(node.dataset.i18nPlaceholder);
  }
  for (const node of document.querySelectorAll("[data-i18n-aria]")) {
    node.setAttribute("aria-label", t(node.dataset.i18nAria));
  }
  document.documentElement.lang = lang;
  document.title = `${t("app.title")} · SailRouter`;
}

function renderLanguageSelect() {
  let html = "";
  for (const code of Object.keys(LANGUAGE_NAMES)) {
    html += `<option value="${code}">${esc(LANGUAGE_NAMES[code])}</option>`;
  }
  const sel = el("lang");
  sel.innerHTML = html;
  sel.value = lang;
}

async function setUpLanguage() {
  lang = chooseLanguage();
  fallbackTexts = await loadTexts(DEFAULT_LANGUAGE);
  texts = lang === DEFAULT_LANGUAGE ? fallbackTexts : await loadTexts(lang);
  countryNames = new Intl.DisplayNames([lang], { type: "region" });
  applyStaticTexts();
  renderLanguageSelect();
}

function el(id) {
  return document.getElementById(id);
}

function esc(text) {
  // Safe in element text and in quoted attributes (titles, data-*).
  const div = document.createElement("div");
  div.textContent = String(text);
  return div.innerHTML.replaceAll('"', "&quot;");
}

function fmt(value, unit) {
  return value === null || value === undefined ? "–" : `${value.toFixed(1)} ${unit}`;
}

async function getJson(path) {
  const resp = await fetch(`${API}/${path}`, { credentials: "same-origin" });
  if (!resp.ok) throw new Error(`${path}: HTTP ${resp.status}`);
  return resp.json();
}

async function postJson(path, body) {
  const resp = await fetch(`${API}/${path}`, {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!resp.ok) throw new Error(`${path}: HTTP ${resp.status}`);
  return resp.json();
}

function currentStation() {
  // The selected station in full (from /api/station), or null while loading.
  return state.detail && state.detail.id === state.station ? state.detail : null;
}

function stationLabel(s) {
  return `${s.name} (${s.id})`;
}

function isDark() {
  return document.documentElement.classList.contains(THEME_DARK_CLASS);
}

function cssColor(name) {
  // A chart colour from the active theme's CSS variables (index.html).
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function modelIndex(modelId) {
  const s = currentStation();
  if (s) for (let i = 0; i < s.models.length; i++) if (s.models[i].id === modelId) return i;
  return 0;
}

function isSci() {
  return state.view === VIEW_SCI;
}

function colorFor(modelId) {
  const palette = isSci() ? SCI_PALETTE : (isDark() ? PALETTE_DARK : PALETTE_BRIGHT);
  return palette[modelIndex(modelId) % palette.length];
}

function dashFor(modelId) {
  // Scientific view: once the colours run out, the next lines are dashed.
  if (!isSci()) return "";
  return SCI_DASHES[Math.floor(modelIndex(modelId) / SCI_PALETTE.length) % SCI_DASHES.length];
}

function obsColor() {
  // The measured line: the app's green, or (scientific view) the text colour.
  return cssColor(isSci() ? "--obs-sci" : "--obs");
}

function renderThemeToggle() {
  const btn = el("theme-toggle");
  btn.textContent = isDark() ? t("app.themeBright") : t("app.themeDark");
  btn.setAttribute("aria-pressed", String(isDark()));
}

function labelFor(modelId) {
  const s = currentStation();
  if (s) for (const m of s.models) if (m.id === modelId) return m.label;
  return modelId;
}

// --- Model tooltips -------------------------------------------------------------

function modelOf(modelId) {
  const s = currentStation();
  if (s) for (const m of s.models) if (m.id === modelId) return m;
  return null;
}

function leadText(hours) {
  if (hours >= 2 * DAY_S / HOUR_S) return t("model.days", { n: Math.round(hours / 24) });
  return t("model.hours", { n: hours });
}

function areaText(domain) {
  // domain: [lat_min, lat_max, lon_min, lon_max], or null for the whole world.
  if (!domain) return t("model.world");
  const [s, n, w, e] = domain;
  return t("model.areaBox", { south: hemi(s, "N", "S"), north: hemi(n, "N", "S"),
    west: hemi(w, "E", "W"), east: hemi(e, "E", "W") });
}

function hemi(value, plus, minus) {
  // 45° N; the letters follow the language (O for Ost, Ouest, Oeste …).
  return `${Math.abs(value)}° ${t(`hemi.${value >= 0 ? plus : minus}`)}`;
}

function cellText(m, cell) {
  // Where the model is read for this station, and (atmospheric models) the
  // height Open-Meteo corrects its temperatures to.
  let text = cell.km < CELL_NEAR_KM
    ? t("model.cellNear")
    : t("model.cellFar", { km: cell.km.toFixed(1), dir: tOr(`compass.${cell.compass}`, cell.compass),
      pos: coordText(cell.lat, cell.lon) });
  if (m.group === GROUP_ATMOS && cell.elevation_m !== null) {
    text += t("model.tempCorrected", { m: Math.round(cell.elevation_m) });
  }
  return text;
}

function modelTooltip(modelId) {
  const m = modelOf(modelId);
  if (!m) return "";
  const lines = [m.label];
  if (m.provider) lines.push(`${t(`provider.${m.provider}`)} · ${t(`modelKind.${m.kind}`)}`);
  lines.push(t("model.grid", { km: m.resolution_km, lead: leadText(m.max_lead_h) }));
  lines.push(t("model.area", { area: areaText(m.domain) }));
  const cells = state.modelCells.station === state.station ? state.modelCells.cells : {};
  lines.push(cells[modelId] ? cellText(m, cells[modelId]) : t("model.cellLoading"));
  return lines.join("\n");
}

async function loadModelCells(id) {
  // Fetched once per station on the server (one small request per model), then saved.
  try {
    const body = await getJson(`model_cells?station=${encodeURIComponent(id)}`);
    if (id !== state.station) return;
    state.modelCells = { station: id, cells: body.cells || {} };
    syncSelection();
  } catch (err) {
    // The tooltips show the fixed facts only.
  }
}

// --- The compared quantity ----------------------------------------------------

function currentVar() {
  return state.variables.get(state.variable) || state.variables.get(VAR_WIND);
}

function isWind() {
  return state.variable === VAR_WIND;
}

function pointValue(p) {
  // Wind points carry speed and direction; every other quantity one value.
  return isWind() ? p.wspd : p.v;
}

function withUnit(text, unit) {
  // "12 kn", "1.5 m", but "75°" and "21.3°C".
  return unit.startsWith("°") ? `${text}${unit}` : `${text} ${unit}`;
}

function valueText(value, v) {
  return value === null || value === undefined ? "–" : withUnit(value.toFixed(v.decimals), v.unit);
}

function renderVariableTabs() {
  // One tab per quantity this station measures (wind always).
  const s = currentStation();
  if (!s) return;
  if (!s.variables.includes(state.variable)) state.variable = VAR_WIND;
  let html = "";
  for (const id of s.variables) {
    const v = state.variables.get(id);
    if (!v) continue;
    html += `<button type="button" role="tab" data-var="${esc(id)}" `
      + `title="${esc(varText(id, "description"))}" aria-selected="${id === state.variable}">`
      + `${esc(varText(id, "label"))}</button>`;
  }
  const tabs = el("var-tabs");
  tabs.innerHTML = html;
  for (const btn of tabs.querySelectorAll("button[data-var]")) {
    btn.addEventListener("click", onVariableTab);
  }
  renderChartTitle();
}

function renderChartTitle() {
  // "Measured wind (green) and forecasts", or the analysis chart's title.
  const value = varText(currentVar().id, "inline");
  const tab = isSci() ? state.chartTab : CHART_TAB_TIME;
  const title = el("chart-title");
  title.textContent = tab === CHART_TAB_TIME ? t("chart.title", { value }) : t(`sci.title.${tab}`, { value });
  title.title = tab === CHART_TAB_TIME ? varText(currentVar().id, "description") : t(`sci.about.${tab}`);
  el("chart-hint").hidden = tab !== CHART_TAB_TIME;
}

// --- Easy / scientific view ------------------------------------------------------

function renderViewSwitch() {
  for (const btn of el("view-switch").querySelectorAll("button[data-view]")) {
    btn.setAttribute("aria-pressed", String(btn.dataset.view === state.view));
  }
  document.documentElement.classList.toggle(SCI_CLASS, isSci());
}

function renderChartTabs() {
  // The analysis charts, only in the scientific view (CSS hides the bar otherwise).
  let html = "";
  for (const tab of CHART_TABS) {
    html += `<button type="button" role="tab" data-tab="${tab}" title="${esc(t(`sci.about.${tab}`))}" `
      + `aria-selected="${tab === state.chartTab}">${esc(t(`sci.tab.${tab}`))}</button>`;
  }
  const bar = el("chart-tabs");
  bar.innerHTML = html;
  for (const btn of bar.querySelectorAll("button[data-tab]")) btn.addEventListener("click", onChartTab);
}

function applyView(view) {
  state.view = view === VIEW_SCI ? VIEW_SCI : VIEW_EASY;
  localStorage.setItem(VIEW_STORAGE_KEY, state.view);
  // A sort by a column the other view lacks falls back to the ranking.
  if (!sortColumn()) state.sort = { key: null, desc: false };
  renderViewSwitch();
  renderChartTabs();
  renderChartTitle();
  renderMethod();
  syncSelection();
  writeUrlState();
}

// --- Method box ---------------------------------------------------------------------

function methodParams() {
  // The numbers the method lines name: settings from the server plus the
  // current sample (hours compared, period, last update).
  const m = state.method || {};
  let hours = 0;
  for (const row of rankingRows()) hours = Math.max(hours, row.n_obs);
  const period = lastScores ? `${isoMinute(lastScores.since)} – ${isoMinute(lastScores.until)} UTC` : "–";
  return {
    tol: m.tolerance_min, z0: m.roughness_m, h: m.target_height_m, delay: m.delay_h,
    kn: m.direction_min_kn, n: m.min_hours, obs: m.obs_interval_min, fc: m.forecast_interval_h,
    pct: m.ci_percent, hours, period,
    updated: lastFinishedAt ? `${isoMinute(lastFinishedAt)} UTC` : "–",
  };
}

function isoMinute(time) {
  return new Date(time * 1000).toISOString().slice(0, 16).replace("T", " ");
}

function renderMethod() {
  if (!isSci()) return;
  const params = methodParams();
  let html = `<p class="method-sample">${esc(t("method.sample", params))}</p><ul>`;
  for (const key of METHOD_LINES) html += `<li>${esc(t(`method.${key}`, params))}</li>`;
  el("method-body").innerHTML = `${html}</ul>`;
}

// --- Header controls ------------------------------------------------------

function renderTrackedSelect() {
  // Quick switch between the tracked stations, most recently viewed first.
  const sel = el("tracked");
  let html = `<option value="">${esc(t("header.trackedOption", { count: state.tracked.length }))}</option>`;
  for (const id of state.tracked) {
    const s = stationsById.get(id);
    if (s) html += `<option value="${esc(id)}">${esc(stationLabel(s))}</option>`;
  }
  sel.innerHTML = html;
  sel.value = state.tracked.includes(state.station) ? state.station : "";
}

function searchMatches(query) {
  // Code matches first (LDSP, 42058), then names containing the text.
  const q = query.trim().toLowerCase();
  if (q.length < SEARCH_MIN_CHARS) return [];
  const byCode = [];
  const byName = [];
  for (const s of state.stations) {
    if (s.id.toLowerCase().startsWith(q)) byCode.push(s);
    else if (s.name.toLowerCase().includes(q)) byName.push(s);
    if (byCode.length >= SEARCH_MAX_RESULTS) break;
  }
  return byCode.concat(byName).slice(0, SEARCH_MAX_RESULTS);
}

function renderSearchResults(query) {
  const box = el("search-results");
  const matches = searchMatches(query);
  box.hidden = matches.length === 0;
  let html = "";
  for (const s of matches) {
    html += `<button type="button" data-station="${esc(s.id)}">${esc(stationLabel(s))}`
      + `<span class="muted"> · ${esc(kindText(s.kind))} · ${esc(regionText(s.region))}</span></button>`;
  }
  box.innerHTML = html;
  for (const btn of box.querySelectorAll("button[data-station]")) {
    // pointerdown, not click: it fires before the field's blur hides the list.
    btn.addEventListener("pointerdown", onSearchResultPick);
  }
}

function closeSearch() {
  el("search-results").hidden = true;
  el("station-search").value = "";
}

function renderBuckets() {
  const box = el("buckets");
  box.innerHTML = "";
  for (let i = 0; i < state.buckets.length; i++) {
    const [from, to] = state.buckets[i];
    const btn = document.createElement("button");
    btn.textContent = `${from}–${to} h`;
    btn.dataset.bucket = String(i + 1);
    btn.setAttribute("aria-pressed", String(state.bucket === i + 1));
    btn.addEventListener("click", onBucketClick);
    box.appendChild(btn);
  }
}

// --- Station card -----------------------------------------------------------

function coordText(lat, lon) {
  // 45.218° N, 14.573° E / 14.114° N, 75.949° W (letters in the page language)
  const ns = t(`hemi.${lat >= 0 ? "N" : "S"}`);
  const ew = t(`hemi.${lon >= 0 ? "E" : "W"}`);
  return `${Math.abs(lat).toFixed(3)}° ${ns}, ${Math.abs(lon).toFixed(3)}° ${ew}`;
}

function countryName(code) {
  // The browser writes the name out in the page language; an unknown code stays as it is.
  if (!code) return "";
  try {
    return countryNames.of(code) || code;
  } catch (err) {
    return code;
  }
}

function elevationText(m) {
  return m === 0 ? t("station.atSeaLevel") : t("station.aboveSeaLevel", { m: Math.round(m) });
}

function stationFacts(s) {
  // Kind · country · sea area · position · height · distance from the sea · anemometer.
  const parts = [kindText(s.kind)];
  const country = countryName(s.country);
  if (country) parts.push(country);
  parts.push(regionText(s.region), coordText(s.lat, s.lon));
  if (s.elevation_m !== null && s.elevation_m !== undefined) parts.push(elevationText(s.elevation_m));
  parts.push(s.coast_km > 0 ? t("station.fromSea", { km: s.coast_km.toFixed(1) }) : t("station.atSea"));
  if (s.height_m !== 10) parts.push(t("station.anemometer", { m: s.height_m.toFixed(1) }));
  return parts.join(" · ");
}

function renderDescription() {
  const s = currentStation();
  const box = el("description");
  if (!s) return;
  if (s.description) {
    box.innerHTML = `${esc(s.description)} <span class="ai-label">${esc(t("station.aiLabel"))}</span>`;
  } else if (state.describing === s.id) {
    box.innerHTML = wheelSvg();
  } else {
    box.innerHTML = "";
  }
}

async function loadDescription(id) {
  // Written once per station and language by SR.Intelligence and saved on the server.
  const s = currentStation();
  if (!s || s.description || !state.chatAvailable) return;
  state.describing = id;
  renderDescription();
  try {
    const body = await getJson(`describe?station=${encodeURIComponent(id)}&lang=${lang}`);
    if (state.detail && state.detail.id === id) state.detail.description = body.description;
  } catch (err) {
    // No description then; the facts above still stand.
  }
  if (state.describing === id) state.describing = null;
  renderDescription();
}

function renderStationInfo(previous) {
  const s = currentStation();
  if (!s) return;
  if (s.silent) dropSilentStation(s.id);
  el("sh-name").innerHTML = `${esc(s.name)}<span class="code">${esc(s.id)}</span>`;
  el("sh-facts").innerHTML = esc(stationFacts(s))
    + (state.tracked.includes(s.id) ? `<span class="badge">${esc(t("station.trackedBadge"))}</span>` : "");
  el("note").textContent = noteText(s);
  renderDescription();
  renderVariableTabs();
  styleMarkers(previous);
  if (!isMapExpanded()) focusStation();
}

function baseNote(s) {
  // A curated station's own note, else one built from its kind, distance and operator.
  if (s.curated) return tOr(`note.station.${s.id}`, s.note);
  return tOr(`note.kind.${s.kind}`, s.note, { km: s.coast_km.toFixed(1), owner: s.operator || "NDBC" });
}

function noteText(s) {
  if (s.silent) return t("station.silent");
  return s.short_record ? `${baseNote(s)} ${t("station.shortRecord")}` : baseNote(s);
}

function withoutId(ids, id) {
  const out = [];
  for (const item of ids) if (item !== id) out.push(item);
  return out;
}

function dropSilentStation(id) {
  // A station that sends no measurements leaves the map, the search and the
  // tracked list; the server stopped collecting it.
  state.tracked = withoutId(state.tracked, id);
  const kept = [];
  for (const s of state.stations) if (s.id !== id) kept.push(s);
  state.stations = kept;
  const marker = markers.get(id);
  if (marker) marker.remove();
  markers.delete(id);
  renderTrackedSelect();
}

// --- Station map ------------------------------------------------------------

function initMap(firstId) {
  // Canvas, not SVG: two thousand markers stay fast.
  stationMap = L.map("map", { zoomControl: true, worldCopyJump: true, preferCanvas: true });
  // The view must exist before markers are added: Leaflet holds layers
  // back until the map has one.
  const first = stationsById.get(firstId) || state.stations[0];
  if (first) stationMap.setView([first.lat, first.lon], MAP_ZOOM_COAST);
  L.tileLayer(TILE_URL, { maxZoom: TILE_MAX_ZOOM, attribution: TILE_ATTRIBUTION }).addTo(stationMap);
  for (const s of state.stations) {
    const marker = L.circleMarker([s.lat, s.lon], markerStyle(s));
    marker.stationId = s.id;
    marker.bindTooltip(`${stationLabel(s)} · ${kindText(s.kind)}`,
      { direction: "top", offset: [0, -6] });
    marker.on("click", onMarkerClick);
    marker.addTo(stationMap);
    markers.set(s.id, marker);
  }
  renderRegionButtons();
}

function markerStyle(s) {
  if (s.id === state.station) return MARKER_SELECTED;
  const fill = { fillColor: MARKER_FILL[s.kind] || MARKER_FILL.airport };
  return Object.assign({}, state.tracked.includes(s.id) ? MARKER_TRACKED : MARKER_BASE, fill);
}

function restyleMarker(id) {
  const s = stationsById.get(id);
  const marker = markers.get(id);
  if (!s || !marker) return;
  const style = markerStyle(s);
  marker.setStyle(style);
  marker.setRadius(style.radius);
  // Only a marker already on the map can move to the front.
  if (id === state.station && marker._map) marker.bringToFront();
}

function styleMarkers(previous) {
  // Only the markers whose look changed: the old and new selection and the tracked ones.
  const ids = new Set(state.tracked);
  ids.add(state.station);
  if (previous) ids.add(previous);
  for (const id of ids) restyleMarker(id);
}

function focusStation() {
  const s = currentStation();
  if (!s || !stationMap) return;
  const zoom = s.map_half_span_deg >= MAP_WIDE_SPAN_DEG ? MAP_ZOOM_WIDE : MAP_ZOOM_COAST;
  stationMap.setView([s.lat, s.lon], zoom);
}

function isMapExpanded() {
  return el("map-wrap").classList.contains("expanded");
}

function fitRegion(region) {
  const points = [];
  for (const s of state.stations) {
    if (region === MAP_REGION_ALL || s.region === region) points.push([s.lat, s.lon]);
  }
  if (points.length) stationMap.fitBounds(points, { padding: [MAP_FIT_PADDING_PX, MAP_FIT_PADDING_PX] });
}

function renderRegionButtons() {
  // The server's sea areas that hold at least one station, then "All".
  const present = new Set();
  for (const s of state.stations) present.add(s.region);
  const regions = [];
  for (const r of state.regions) if (present.has(r)) regions.push(r);
  regions.push(MAP_REGION_ALL);
  let html = "";
  for (const r of regions) {
    const label = r === MAP_REGION_ALL ? t("map.all") : regionText(r);
    html += `<button type="button" data-region="${esc(r)}">${esc(label)}</button>`;
  }
  const box = el("map-regions");
  box.innerHTML = html;
  for (const btn of box.querySelectorAll("button[data-region]")) {
    btn.addEventListener("click", onRegionClick);
  }
}

function expandMap() {
  el("map-wrap").classList.add("expanded");
  stationMap.invalidateSize();
  const s = currentStation();
  fitRegion(s ? s.region : MAP_REGION_ALL);
}

function collapseMap() {
  el("map-wrap").classList.remove("expanded");
  stationMap.invalidateSize();
  focusStation();
}

function stationPath(id) {
  // The station in full, with its description in the page language.
  return `station?station=${encodeURIComponent(id)}&lang=${lang}`;
}

function moveToFront(list, id) {
  const out = [id];
  for (const item of list) if (item !== id) out.push(item);
  return out;
}

async function selectStation(id) {
  // Open a station: mark it viewed (a new one is tracked and its last week
  // loaded on the server, shown by the progress bar), load its details and data.
  if (id === state.station && state.detail) return;
  const previous = state.station;
  state.station = id;
  state.hidden.clear();
  state.zoom = null;
  closeSearch();
  // The conversation was about the previous station; it does not fit this one.
  if (previous && previous !== id) clearExplain();
  try {
    const [track, detail] = await Promise.all([
      postJson("track", { station: id }), getJson(stationPath(id))]);
    state.detail = detail;
    if (!track.silent) state.tracked = moveToFront(state.tracked, id);
    if (track.loading) kickStatus();
  } catch (err) {
    el("note").textContent = t("station.openFailed", { error: err.message });
    return;
  }
  renderTrackedSelect();
  renderStationInfo(previous);
  refresh();
  loadDescription(id);
  loadModelCells(id);
}

// --- Ranking ----------------------------------------------------------------

function modelCell(row) {
  // Checkbox (shown in the chart or not), colour swatch and name.
  const checked = state.hidden.has(row.model) ? "" : "checked";
  return `<td><label title="${esc(modelTooltip(row.model))}">`
    + `<input type="checkbox" data-model="${esc(row.model)}" ${checked}> `
    + `${swatchHtml(row.model)}${esc(row.label)}</label></td>`;
}

function headColumns() {
  const direction = currentVar().kind === KIND_DIRECTION;
  if (isSci()) {
    if (isWind()) return HEAD_SCI.concat(HEAD_SCI_WIND_EXTRA);
    return direction ? HEAD_SCI_DIRECTION : HEAD_SCI;
  }
  if (isWind()) return HEAD_WIND;
  return direction ? HEAD_DIRECTION : HEAD_SCALAR;
}

function hoursColumn() {
  return isSci() ? COL_HOURS_SCI : COL_HOURS;
}

function columnByKey(key) {
  for (const col of [COL_MODEL, ...headColumns(), hoursColumn()]) if (col.key === key) return col;
  return null;
}

function fieldValue(row, key) {
  // A row's value for a column key; "sci.mae" reaches into the row's sci numbers.
  let value = row;
  for (const part of key.split(".")) value = value === null || value === undefined ? value : value[part];
  return value;
}

function swatchHtml(modelId) {
  // The model's colour; in the scientific view a short line, dashed where the line is.
  const dash = dashFor(modelId);
  if (!dash) return `<span class="swatch" style="background:${colorFor(modelId)}"></span>`;
  return `<svg class="swatch-line" width="16" height="6"><line x1="0" y1="3" x2="16" y2="3" `
    + `stroke="${colorFor(modelId)}" stroke-width="2" stroke-dasharray="${dash}"/></svg>`;
}

function sortColumn() {
  return state.sort.key === null ? null : columnByKey(state.sort.key);
}

function sortButton(col) {
  // The header text as a button; the sorted column shows its direction.
  const active = state.sort.key === col.key;
  const mark = active ? (state.sort.desc ? SORT_MARK_DOWN : SORT_MARK_UP) : "";
  const title = t(`ranking.col.${col.text}.title`) + t("ranking.sortHint");
  return `<button type="button" class="sort" data-sort="${esc(col.key)}" data-active="${active}" `
    + `title="${esc(title)}">${esc(t(`ranking.col.${col.text}.name`))}${mark}</button>`;
}

function ariaSort(col) {
  if (state.sort.key !== col.key) return "none";
  return state.sort.desc ? "descending" : "ascending";
}

function renderRankingHead() {
  let html = `<th title="${esc(t("ranking.rankTitle"))}">#</th><th aria-sort="${ariaSort(COL_MODEL)}">`
    + `<input type="checkbox" id="toggle-all" checked title="${esc(t("ranking.toggleAllTitle"))}"> `
    + `${sortButton(COL_MODEL)}</th>`;
  for (const col of [...headColumns(), hoursColumn()]) {
    html += `<th class="num" aria-sort="${ariaSort(col)}">${sortButton(col)}</th>`;
  }
  const head = el("ranking-head");
  head.innerHTML = `<tr>${html}</tr>`;
  el("toggle-all").addEventListener("change", onToggleAll);
  for (const btn of head.querySelectorAll("button[data-sort]")) {
    btn.addEventListener("click", onSortClick);
  }
}

function sortValue(row, col) {
  // The value a row sorts by, or null (no score yet: always last).
  const value = fieldValue(row, col.key);
  if (value === null || value === undefined) return null;
  return col.abs ? Math.abs(value) : value;
}

function compareRows(a, b) {
  const col = sortColumn();
  const va = sortValue(a, col);
  const vb = sortValue(b, col);
  if (va === null || vb === null) return (va === null) - (vb === null);
  const d = col.byName ? String(va).localeCompare(String(vb), lang) : va - vb;
  return state.sort.desc ? -d : d;
}

function sortedRows(rows) {
  return sortColumn() ? rows.slice().sort(compareRows) : rows;
}

function turnMark(turn) {
  // Which way the forecast direction is off on average: ↻ clockwise (veered,
  // to the right facing the wind), ↺ counter-clockwise (backed); nothing
  // when the lean is too small to mean anything.
  if (turn === null || turn === undefined || Math.abs(turn) < TURN_MIN_DEG) return "";
  const deg = Math.round(Math.abs(turn));
  const right = turn > 0;
  const title = t(right ? "ranking.turnRight" : "ranking.turnLeft", { deg });
  return ` <span class="turn" title="${esc(title)}">${right ? TURN_RIGHT : TURN_LEFT} ${deg}°</span>`;
}

function windCells(row) {
  const bias = row.bias_kn > 0 ? `+${row.bias_kn.toFixed(1)} kn` : fmt(row.bias_kn, "kn");
  return `<td class="num">${fmt(row.mae_kn, "kn")}</td><td class="num">${bias}</td>`
    + `<td class="num">${fmt(row.dir_mae_deg, "°")}${turnMark(row.dir_bias_deg)}</td>`
    + `<td class="num">${fmt(row.gust_mae_kn, "kn")}</td>`;
}

function valueCells(row) {
  const v = currentVar();
  if (v.kind === KIND_DIRECTION) return `<td class="num">${valueText(row.mae, v)}${turnMark(row.bias)}</td>`;
  return `<td class="num">${valueText(row.mae, v)}</td>`
    + `<td class="num">${row.bias > 0 ? "+" : ""}${valueText(row.bias, v)}</td>`;
}

function sciDecimals() {
  return Math.min(currentVar().decimals + 1, SCI_MAX_DECIMALS);
}

function sciUnit() {
  return isWind() ? "kn" : currentVar().unit;
}

function withCi(value, ci, signed) {
  // "3.11 ± 0.57 kn": the value and its 95 % interval.
  if (value === null || value === undefined) return "–";
  const d = sciDecimals();
  const text = `${signed && value > 0 ? "+" : ""}${value.toFixed(d)}`;
  const margin = ci === null || ci === undefined ? "" : ` <span class="ci">± ${ci.toFixed(d)}</span>`;
  return `${withUnit(text, sciUnit())}${margin}`;
}

function isMissing(value) {
  return value === null || value === undefined;
}

function skillText(skill) {
  // Skill against persistence as a percentage: +48 % beats it, -20 % does worse.
  return isMissing(skill) ? "–" : `${skill > 0 ? "+" : ""}${Math.round(skill * 100)} %`;
}

function sciCell(row, col) {
  // One scientific column's cell, formatted for its kind of number.
  const s = row.sci || {};
  if (col.key === "sci.mae") return withCi(s.mae, s.mae_ci, false) + (isWind() ? "" : turnMark(s.bias));
  if (col.key === "sci.bias") return withCi(s.bias, s.bias_ci, true);
  if (col.key === "sci.rmse") return isMissing(s.rmse) ? "–" : withUnit(s.rmse.toFixed(sciDecimals()), sciUnit());
  if (col.key === "sci.r") return isMissing(s.r) ? "–" : s.r.toFixed(CORR_DECIMALS);
  if (col.key === "sci.skill") return skillText(s.skill);
  if (col.key === "dir_mae_deg") return fmt(row.dir_mae_deg, "°") + turnMark(row.dir_bias_deg);
  return fmt(row.gust_mae_kn, "kn");
}

function sciCells(row) {
  let html = "";
  for (const col of headColumns()) html += `<td class="num">${sciCell(row, col)}</td>`;
  return html;
}

function valueCellsFor(row) {
  if (isSci()) return sciCells(row);
  return isWind() ? windCells(row) : valueCells(row);
}

function rankingRow(row, rank) {
  const attrs = `data-model="${esc(row.model)}"`;
  if (row.status !== "ok") {
    return `<tr ${attrs}><td></td>${modelCell(row)}`
      + `<td class="num muted" colspan="${headColumns().length}">`
      + `${esc(t("ranking.collecting", { n: row.n_obs, min: state.minObs }))}</td>`
      + `<td class="num">${row.n_obs}</td></tr>`;
  }
  // Scientific view: the shared rank (equal within the noise), else the position.
  const shown = isSci() ? row.rank : rank;
  return `<tr ${attrs} class="${shown === 1 ? "best" : ""}"><td>${shown}</td>${modelCell(row)}`
    + valueCellsFor(row) + `<td class="num">${row.n_obs}</td></tr>`;
}

function rankingRows() {
  const bucket = lastScores ? lastScores.buckets[state.bucket - 1] : null;
  return bucket ? bucket.models : [];
}

function renderRanking() {
  // The rank stays the error ranking (the server's order), however the list is sorted.
  const rows = rankingRows();
  const ranks = new Map();
  for (const row of rows) if (row.status === "ok") ranks.set(row.model, ranks.size + 1);
  let html = "";
  for (const row of sortedRows(rows)) html += rankingRow(row, ranks.get(row.model) || 0);
  renderRankingHead();
  const body = el("ranking");
  body.innerHTML = html || `<tr><td colspan="${headColumns().length + 3}" class="muted">`
    + `${esc(t("ranking.noForecasts"))}</td></tr>`;
  for (const box of body.querySelectorAll("input[data-model]")) {
    box.addEventListener("change", onModelToggle);
  }
  for (const tr of body.querySelectorAll("tr[data-model]")) {
    tr.addEventListener("click", onRowClick);
  }
  const all = el("toggle-all");
  all.checked = rows.length > 0 && state.hidden.size === 0;
  all.indeterminate = state.hidden.size > 0 && state.hidden.size < rows.length;
}

// --- Chart ------------------------------------------------------------------

function viewRange(series) {
  // The visible time window: the zoom if one is set, else the whole period.
  return state.zoom || { from: series.since, to: series.until };
}

function visibleExtent(series, view) {
  // [lowest, highest] value drawn in the window (shown models only), or null.
  let lo = Infinity;
  let hi = -Infinity;
  const lists = [series.observations];
  for (const id of Object.keys(series.models)) if (!state.hidden.has(id)) lists.push(series.models[id]);
  for (const points of lists) {
    for (const p of points) {
      const value = pointValue(p);
      if (value === null || value === undefined || p.t < view.from || p.t > view.to) continue;
      lo = Math.min(lo, value);
      hi = Math.max(hi, value);
    }
  }
  return lo <= hi ? [lo, hi] : null;
}

function niceStep(span) {
  // The step of 1, 2 or 5 times a power of ten giving about Y_TICKS_TARGET lines.
  const raw = span > 0 ? span / Y_TICKS_TARGET : 1;
  const power = 10 ** Math.floor(Math.log10(raw));
  for (const m of NICE_STEPS) if (m * power >= raw) return m * power;
  return 10 * power;
}

function valueAxis(series, view) {
  // {min, max, step} of the value axis for the current quantity.
  const v = currentVar();
  if (v.kind === KIND_DIRECTION) return { min: 0, max: DIRECTION_MAX_DEG, step: DIRECTION_STEP_DEG };
  const extent = visibleExtent(series, view) || [0, 1];
  const lo = v.from_zero ? 0 : extent[0];
  const step = niceStep(extent[1] - lo);
  const min = Math.floor(lo / step) * step;
  const max = Math.max(Math.ceil(extent[1] / step) * step, min + step);
  return { min, max, step };
}

function chartScales(series, width, height) {
  const view = viewRange(series);
  return {
    width, height,
    y: valueAxis(series, view),
    since: view.from,
    until: view.to,
    span: Math.max(1, view.to - view.from),
    w: Math.max(1, width - MARGIN.left - MARGIN.right),
    h: Math.max(1, height - MARGIN.top - MARGIN.bottom),
    colors: {
      obs: obsColor(), grid: cssColor("--grid"),
      timeGrid: cssColor("--time-grid"), axis: cssColor("--axis-text"),
    },
  };
}

// Times are called `time`, never `t`: t() is the text function.
function xOf(sc, time) {
  return MARGIN.left + ((time - sc.since) / sc.span) * sc.w;
}

function tOf(sc, x) {
  return sc.since + ((x - MARGIN.left) / sc.w) * sc.span;
}

function yOf(sc, value) {
  return MARGIN.top + sc.h - ((value - sc.y.min) / (sc.y.max - sc.y.min)) * sc.h;
}

function stepDecimals(step) {
  // Enough decimals to tell the axis labels apart (0.2 m needs one).
  return Math.max(0, -Math.floor(Math.log10(step)));
}

function timeTickStep(span) {
  for (const step of TIME_TICK_STEPS_S) if (span / step <= MAX_TIME_TICKS) return step;
  return TIME_TICK_STEPS_S[TIME_TICK_STEPS_S.length - 1];
}

function timeLabel(time, step) {
  const iso = new Date(time * 1000).toISOString();
  return step >= DAY_S ? iso.slice(5, 10) : `${iso.slice(5, 10)} ${iso.slice(11, 13)}h`;
}

function axesSvg(sc) {
  // Horizontal lines at the value step; vertical lines at a step that fits the window.
  let svg = "";
  const unit = currentVar().unit;
  const decimals = stepDecimals(sc.y.step);
  const lines = Math.round((sc.y.max - sc.y.min) / sc.y.step);
  for (let i = 0; i <= lines; i++) {
    const value = sc.y.min + i * sc.y.step;
    const y = yOf(sc, value).toFixed(1);
    svg += `<line x1="${MARGIN.left}" x2="${sc.width - MARGIN.right}" y1="${y}" y2="${y}" stroke="${sc.colors.grid}"/>`;
    svg += `<text x="${MARGIN.left - 6}" y="${y}" fill="${sc.colors.axis}" font-size="11" text-anchor="end" dominant-baseline="middle">${esc(withUnit(value.toFixed(decimals), unit))}</text>`;
  }
  const step = timeTickStep(sc.span);
  for (let time = Math.ceil(sc.since / step) * step; time <= sc.until; time += step) {
    const x = xOf(sc, time).toFixed(1);
    svg += `<line x1="${x}" x2="${x}" y1="${MARGIN.top}" y2="${sc.height - MARGIN.bottom}" stroke="${sc.colors.timeGrid}"/>`;
    svg += `<text x="${x}" y="${sc.height - 6}" fill="${sc.colors.axis}" font-size="11" text-anchor="middle">${timeLabel(time, step)}</text>`;
  }
  return svg;
}

function polyline(points, sc, color, width, dash) {
  let d = "";
  let n = 0;
  for (const p of points) {
    const value = pointValue(p);
    if (value === null || value === undefined) continue;
    d += `${xOf(sc, p.t).toFixed(1)},${yOf(sc, value).toFixed(1)} `;
    n += 1;
  }
  if (n < 2) return "";
  const dashAttr = dash ? ` stroke-dasharray="${dash}"` : "";
  return `<polyline points="${d}" fill="none" stroke="${color}" stroke-width="${width}"${dashAttr} stroke-linejoin="round"/>`;
}

function dots(points, sc, color, radius) {
  let svg = "";
  for (const p of points) {
    const value = pointValue(p);
    if (value === null || value === undefined) continue;
    svg += `<circle cx="${xOf(sc, p.t).toFixed(1)}" cy="${yOf(sc, value).toFixed(1)}" r="${radius}" fill="${color}"/>`;
  }
  return svg;
}

function seriesSvg(points, sc, color, obs, dash) {
  // A line, or dots for a direction.
  if (currentVar().kind === KIND_DIRECTION) {
    return dots(points, sc, color, obs ? DOT_RADIUS_OBS_PX : DOT_RADIUS_MODEL_PX);
  }
  return polyline(points, sc, color, obs ? OBS_LINE_PX : MODEL_LINE_PX, dash);
}

function renderChart(series) {
  // The time series, or in the scientific view the chosen analysis chart.
  if (isSci() && state.chartTab !== CHART_TAB_TIME) {
    renderSciChart(series);
    return;
  }
  renderTimeChart(series);
}

function axisTitleSvg(sc) {
  // Scientific view: the value axis named with its unit, e.g. "Wind [kn]".
  if (!isSci()) return "";
  const title = `${varText(currentVar().id, "label")} [${currentVar().unit}]`;
  const y = MARGIN.top + sc.h / 2;
  return `<text x="12" y="${y}" fill="${sc.colors.axis}" font-size="11" text-anchor="middle" `
    + `transform="rotate(-90 12 ${y})">${esc(title)}</text>`;
}

function renderTimeChart(series) {
  const box = el("chart-box").getBoundingClientRect();
  const sc = chartScales(series, Math.round(box.width), Math.round(box.height));
  let lines = "";
  for (const id of Object.keys(series.models)) {
    if (!state.hidden.has(id)) lines += seriesSvg(series.models[id], sc, colorFor(id), false, dashFor(id));
  }
  lines += seriesSvg(series.observations, sc, sc.colors.obs, true, "");
  // Lines are clipped to the plot area so a zoomed window does not spill over the axes.
  const clip = `<clipPath id="plot-clip"><rect x="${MARGIN.left}" y="${MARGIN.top}" `
    + `width="${sc.w}" height="${sc.h}"/></clipPath>`;
  const chart = el("chart");
  chart.setAttribute("viewBox", `0 0 ${sc.width} ${sc.height}`);
  chart.innerHTML = `<defs>${clip}</defs>${axesSvg(sc)}${axisTitleSvg(sc)}`
    + `<g clip-path="url(#plot-clip)">${lines}</g>`;
  lastScale = sc;
  sciBox = null;
  el("chart-box").classList.remove(ANALYSIS_CLASS);
  el("zoom-reset").hidden = !state.zoom;
}

function renderSciChart(series) {
  // Lead time, scatter, daily cycle or Taylor diagram (science.js); no zoom
  // or hover there.
  const box = el("chart-box").getBoundingClientRect();
  const width = Math.round(box.width);
  const height = Math.round(box.height);
  const chart = el("chart");
  chart.setAttribute("viewBox", `0 0 ${width} ${height}`);
  // The ring marks the point the hover picked (scatter, Taylor).
  chart.innerHTML = sciChartSvg(state.chartTab, series, lastScores, width, height)
    + `<circle id="sci-mark" r="${SCI_MARK_RADIUS_PX}" fill="none" stroke="${cssColor("--theme-text-primary")}" `
    + `stroke-width="2" visibility="hidden"/>`;
  lastScale = null;
  sciBox = { width, height };
  el("chart-box").classList.add(ANALYSIS_CLASS);
  hideHover();
  el("zoom-reset").hidden = true;
}

function showSciHover(x, y) {
  // The analysis chart's tooltip, with a column line or a ring on the picked point.
  const hover = sciHoverAt(x, y);
  if (!hover) {
    hideHover();
    return;
  }
  const cursor = el("chart-cursor");
  cursor.hidden = hover.cursorX === null;
  if (hover.cursorX !== null) {
    cursor.style.left = `${hover.cursorX}px`;
    cursor.style.top = `${sciHover.fr.top}px`;
    cursor.style.height = `${sciHover.fr.h}px`;
  }
  const mark = el("sci-mark");
  mark.setAttribute("visibility", hover.mark ? "visible" : "hidden");
  if (hover.mark) {
    mark.setAttribute("cx", hover.mark[0].toFixed(1));
    mark.setAttribute("cy", hover.mark[1].toFixed(1));
  }
  const tip = el("chart-tip");
  tip.innerHTML = hover.html;
  tip.hidden = false;
  const anchorX = hover.mark ? hover.mark[0] : hover.cursorX;
  placeTip(tip, anchorX, hover.mark ? hover.mark[1] : sciHover.fr.top, sciBox.width, sciBox.height);
}

function placeTip(tip, x, y, width, height) {
  // Beside x (flipped left near the right edge), from y down, kept inside the box.
  const flip = x + TIP_OFFSET_PX + tip.offsetWidth > width;
  tip.style.left = `${flip ? x - TIP_OFFSET_PX - tip.offsetWidth : x + TIP_OFFSET_PX}px`;
  tip.style.top = `${Math.max(0, Math.min(y, height - tip.offsetHeight))}px`;
}

// --- Chart zoom and hover ---------------------------------------------------

function boxX(event) {
  return event.clientX - el("chart-box").getBoundingClientRect().left;
}

function boxY(event) {
  return event.clientY - el("chart-box").getBoundingClientRect().top;
}

function inPlot(x) {
  return lastScale !== null && x >= MARGIN.left && x <= MARGIN.left + lastScale.w;
}

function setView(from, to) {
  // Show [from, to], kept inside the whole period; the whole period itself
  // (or wider) means no zoom at all.
  const full = { from: lastSeries.since, to: lastSeries.until };
  const span = Math.min(Math.max(to - from, ZOOM_MIN_SPAN_S), full.to - full.from);
  if (span >= full.to - full.from) {
    state.zoom = null;
  } else {
    const start = Math.min(Math.max(from, full.from), full.to - span);
    state.zoom = { from: start, to: start + span };
  }
  renderChart(lastSeries);
}

function zoomAt(x, factor) {
  // Zoom by `factor` (<1 in, >1 out) keeping the time under x in place.
  const view = viewRange(lastSeries);
  const time = tOf(lastScale, x);
  setView(time - (time - view.from) * factor, time + (view.to - time) * factor);
}

function panBy(dx) {
  // Move the window by dx pixels (dragging right shows earlier hours).
  const view = drag.view;
  const dt = (dx / lastScale.w) * (view.to - view.from);
  setView(view.from - dt, view.to - dt);
}

function resetZoom() {
  state.zoom = null;
  hideHover();
  if (lastSeries) renderChart(lastSeries);
}

function nearestObservation(time) {
  // Binary search in the time-sorted observations; null when none is close.
  const obs = lastSeries.observations;
  let lo = 0;
  let hi = obs.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (obs[mid].t < time) lo = mid + 1; else hi = mid;
  }
  let best = null;
  for (const i of [lo - 1, lo]) {
    if (i < 0 || i >= obs.length) continue;
    if (!best || Math.abs(obs[i].t - time) < Math.abs(best.t - time)) best = obs[i];
  }
  return best && Math.abs(best.t - time) <= HOVER_MATCH_S ? best : null;
}

function modelValueAt(points, time) {
  for (const p of points) if (p.t === time) return p;
  return null;
}

function dirText(deg) {
  return deg === null || deg === undefined ? "" : ` · ${Math.round(deg)}°`;
}

function measuredTip(obs) {
  if (!isWind()) return `<strong>${esc(valueText(obs.v, currentVar()))}</strong>`;
  return `<strong>${obs.wspd.toFixed(0)} kn</strong>${dirText(obs.wdir)}`
    + `${obs.gust ? ` · ${esc(t("chart.gust"))} ${obs.gust.toFixed(0)} kn` : ""}`;
}

function forecastTip(p) {
  if (!isWind()) return `<strong>${esc(valueText(p.v, currentVar()))}</strong>`;
  return `<strong>${p.wspd.toFixed(1)} kn</strong>${dirText(p.wdir)}`;
}

function tipRows(time) {
  const obs = nearestObservation(time);
  let html = obs
    ? `<div><span class="swatch" style="background:${obsColor()}"></span>`
      + `${esc(t("chart.measured"))} ${measuredTip(obs)}</div>`
    : `<div class="muted">${esc(t("chart.noMeasurement"))}</div>`;
  for (const id of Object.keys(lastSeries.models)) {
    if (state.hidden.has(id)) continue;
    const p = modelValueAt(lastSeries.models[id], time);
    if (!p) continue;
    html += `<div>${swatchHtml(id)}${esc(labelFor(id))} ${forecastTip(p)}</div>`;
  }
  return html;
}

function showHover(x) {
  const time = Math.round(tOf(lastScale, x) / HOUR_S) * HOUR_S;
  const cx = xOf(lastScale, time);
  const cursor = el("chart-cursor");
  cursor.style.left = `${cx}px`;
  cursor.style.top = `${MARGIN.top}px`;
  cursor.style.height = `${lastScale.h}px`;
  cursor.hidden = false;
  const tip = el("chart-tip");
  tip.innerHTML = `<div class="tip-time">${new Date(time * 1000).toISOString().slice(5, 16).replace("T", " ")} UTC</div>`
    + tipRows(time);
  tip.hidden = false;
  placeTip(tip, cx, MARGIN.top, lastScale.width, lastScale.height);
}

function hideHover() {
  el("chart-cursor").hidden = true;
  el("chart-tip").hidden = true;
  const mark = el("sci-mark");
  if (mark) mark.setAttribute("visibility", "hidden");
}

function renderLegend(series) {
  let html = `<button type="button" id="show-all">${esc(t("chart.all"))}</button>`
    + `<button type="button" id="show-none">${esc(t("chart.none"))}</button>`;
  for (const id of Object.keys(series.models)) {
    const checked = state.hidden.has(id) ? "" : "checked";
    html += `<label title="${esc(modelTooltip(id))}"><input type="checkbox" data-model="${esc(id)}" ${checked}> `
      + `${swatchHtml(id)}${esc(labelFor(id))}</label>`;
  }
  const legend = el("legend");
  legend.innerHTML = html;
  for (const box of legend.querySelectorAll("input[data-model]")) {
    box.addEventListener("change", onModelToggle);
  }
  el("show-all").addEventListener("click", onShowAll);
  el("show-none").addEventListener("click", onShowNone);
}

function redrawChart() {
  if (!lastSeries) return;
  renderChart(lastSeries);
  renderLegend(lastSeries);
}

function syncSelection() {
  // The list and the legend show the same selection; redraw both and the chart.
  renderRanking();
  redrawChart();
}

function showAll() {
  state.hidden.clear();
  syncSelection();
}

function showNone() {
  const s = currentStation();
  if (s) for (const m of s.models) state.hidden.add(m.id);
  syncSelection();
}

// --- List/chart splitter ----------------------------------------------------

function setListHeight(px) {
  const col = el("right-col").getBoundingClientRect();
  const splitter = el("splitter").getBoundingClientRect();
  const max = col.height - splitter.height - SPLIT_MIN_CHART_PX;
  const height = Math.round(Math.max(SPLIT_MIN_LIST_PX, Math.min(px, max)));
  const card = el("ranking-card");
  card.style.flex = "none";
  card.style.height = `${height}px`;
  return height;
}

function restoreListHeight() {
  const saved = Number(localStorage.getItem(SPLIT_STORAGE_KEY));
  if (saved > 0) setListHeight(saved);
}

function saveListHeight() {
  localStorage.setItem(SPLIT_STORAGE_KEY, String(el("ranking-card").getBoundingClientRect().height));
}

function onSplitDown(event) {
  splitDrag = el("ranking-card").getBoundingClientRect().top;
  el("splitter").classList.add("dragging");
  el("splitter").setPointerCapture(event.pointerId);
}

function onSplitMove(event) {
  if (splitDrag === null) return;
  setListHeight(event.clientY - splitDrag);
}

function onSplitUp(event) {
  if (splitDrag === null) return;
  splitDrag = null;
  el("splitter").classList.remove("dragging");
  el("splitter").releasePointerCapture(event.pointerId);
  saveListHeight();
}

function onSplitKey(event) {
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
  event.preventDefault();
  const now = el("ranking-card").getBoundingClientRect().height;
  setListHeight(now + (event.key === "ArrowDown" ? SPLIT_KEY_STEP_PX : -SPLIT_KEY_STEP_PX));
  saveListHeight();
}

// --- Left/right splitter ----------------------------------------------------

function setLeftWidth(px) {
  const main = document.querySelector("main");
  const room = main.getBoundingClientRect().width - COL_MIN_RIGHT_PX;
  const width = Math.round(Math.max(COL_MIN_LEFT_PX, Math.min(px, COL_MAX_LEFT_PX, room)));
  main.style.setProperty("--left-w", `${width}px`);
}

function currentLeftWidth() {
  return el("station-card").parentElement.getBoundingClientRect().width;
}

function restoreLeftWidth() {
  const saved = Number(localStorage.getItem(COL_STORAGE_KEY));
  if (saved > 0) setLeftWidth(saved);
}

function saveLeftWidth() {
  localStorage.setItem(COL_STORAGE_KEY, String(currentLeftWidth()));
}

function onColDown(event) {
  colDrag = el("station-card").parentElement.getBoundingClientRect().left;
  el("col-splitter").classList.add("dragging");
  el("col-splitter").setPointerCapture(event.pointerId);
}

function onColMove(event) {
  if (colDrag === null) return;
  setLeftWidth(event.clientX - colDrag);
}

function onColUp(event) {
  if (colDrag === null) return;
  colDrag = null;
  el("col-splitter").classList.remove("dragging");
  el("col-splitter").releasePointerCapture(event.pointerId);
  saveLeftWidth();
}

function onColKey(event) {
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  event.preventDefault();
  const step = event.key === "ArrowRight" ? SPLIT_KEY_STEP_PX : -SPLIT_KEY_STEP_PX;
  setLeftWidth(currentLeftWidth() + step);
  saveLeftWidth();
}

// --- Local situation (SR.Intelligence) ---------------------------------------

function richText(text) {
  // Escaped, then **bold**, "- " list lines and blank-line paragraphs.
  const blocks = esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").split(/\n\s*\n/);
  let html = "";
  for (const block of blocks) {
    const lines = block.split("\n");
    if (lines.every(isListLine)) {
      html += `<ul>${lines.map(listItem).join("")}</ul>`;
    } else {
      html += `<p>${lines.join("<br>")}</p>`;
    }
  }
  return html;
}

function isListLine(line) {
  return /^\s*[-•]\s+/.test(line);
}

function listItem(line) {
  return `<li>${line.replace(/^\s*[-•]\s+/, "")}</li>`;
}

function explainStepIndex() {
  // The step to show for the time since the request started (paced by time:
  // the server answers in one go, so it cannot report the model's progress).
  const elapsed = Date.now() - state.explainStartedAt;
  let index = 0;
  for (let i = 0; i < EXPLAIN_STEPS.length; i++) if (elapsed >= EXPLAIN_STEPS[i].atMs) index = i;
  return index;
}

function explainStepItem(i, current) {
  // One step: ✓ when finished, the turning wheel while current, empty later.
  const text = esc(t(`explain.steps.${EXPLAIN_STEPS[i].key}`));
  if (i < current) return `<li class="done"><span class="step-mark">${EXPLAIN_DONE_MARK}</span>${text}</li>`;
  if (i > current) return `<li class="todo"><span class="step-mark"></span>${text}</li>`;
  return `<li class="current"><span class="step-mark">${wheelSvg()}</span>${text}…</li>`;
}

function explainProgress() {
  const current = explainStepIndex();
  state.explainShownStep = current;
  let html = "";
  for (let i = 0; i < EXPLAIN_STEPS.length; i++) html += explainStepItem(i, current);
  return `<ol class="explain-steps">${html}</ol>`;
}

function onExplainTick() {
  // Moves the list on when the next step is due (redrawing only then, so
  // the wheel keeps turning smoothly).
  if (state.busy && explainStepIndex() !== state.explainShownStep) renderExplain();
}

function explainContent() {
  // What the box shows: the progress while writing, the explanation, an
  // error, or the hint (or that SR.Intelligence is not set up).
  if (state.busy) return explainProgress();
  if (state.explanation) {
    return `${richText(state.explanation)}<p class="ai-label">${esc(t("station.aiLabel"))}</p>`;
  }
  if (state.explainError) return `<p class="muted">${esc(state.explainError)}</p>`;
  const hint = state.chatAvailable ? t("explain.hint") : t("explain.errors.chat_unavailable");
  return `<p class="muted">${esc(hint)}</p>`;
}

function explainKey() {
  // What an explanation is about: station, quantity, period, lead time, language.
  return [state.station, state.variable, state.days, state.bucket, lang].join("|");
}

function alreadyExplained() {
  // The explanation on screen is for exactly the current selection.
  return state.explanation !== null && state.explainedKey === explainKey();
}

function renderExplain() {
  el("explain-box").innerHTML = explainContent();
  const same = alreadyExplained();
  const button = el("explain-local");
  button.disabled = state.busy || !state.chatAvailable || same;
  button.title = same ? t("explain.sameData") : "";
}

function clearExplain() {
  // A new station: its own explanation, on request; a late answer for the
  // previous one is dropped.
  state.explanation = null;
  state.explainedKey = null;
  state.explainError = null;
  state.busy = false;
  explainGeneration += 1;
  renderExplain();
}

function explainError(data) {
  return tOr(`explain.errors.${data.error}`, t("explain.errors.chat_failed"));
}

async function requestExplain() {
  // SR.Intelligence explains the local situation from what the page shows.
  if (state.busy || !state.chatAvailable || alreadyExplained()) return;
  const key = explainKey();
  state.busy = true;
  state.explainError = null;
  state.explainStartedAt = Date.now();
  renderExplain();
  const body = { station: state.station, days: state.days, bucket: state.bucket, var: state.variable, lang };
  const generation = explainGeneration;
  let text = null;
  let error = null;
  try {
    const resp = await fetch(`${API}/explain`, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const data = await resp.json();
    if (resp.ok) text = data.explanation; else error = explainError(data);
  } catch (err) {
    error = t("explain.errors.chat_failed");
  }
  if (generation !== explainGeneration) return;  // the station changed meanwhile
  state.busy = false;
  if (text) {
    state.explanation = text;
    state.explainedKey = key;
  } else {
    state.explainError = error;
  }
  renderExplain();
}

// --- Download progress ------------------------------------------------------

function renderProgress(status) {
  // The big card while a run is busy, unless this run was sent to the
  // background; then the small bar in the top bar.
  const background = status.started_at === dismissedRun;
  el("progress-overlay").hidden = !status.busy || background;
  el("progress").hidden = !status.busy || !background;
  if (!status.busy) return;
  const pct = status.total ? Math.round((100 * status.done) / status.total) : 0;
  const phase = tOr(`progress.phase.${status.phase}.title`, t("progress.loading"));
  const count = t("progress.count", { done: status.done, total: status.total });
  const current = currentStep(status);
  el("progress-fill").style.width = `${pct}%`;
  el("progress-text").textContent = `${phase} · ${count}${current ? ` · ${current}` : ""}`;
  el("po-fill").style.width = `${pct}%`;
  el("po-title").textContent = phase;
  el("po-explain").textContent = tOr(`progress.phase.${status.phase}.explain`, "");
  el("po-count").textContent = count;
  el("po-current").textContent = current;
  currentRun = status.started_at;
}

function currentStep(status) {
  // "Measurements · Rijeka Arpt (LDRI)": the step in the page language, then the station.
  if (!status.current) return "";
  return status.step ? `${tOr(`progress.step.${status.step}`, status.step)} · ${status.current}` : status.current;
}

async function pollStatus() {
  let busy = false;
  try {
    const status = await getJson("status");
    busy = status.busy;
    renderProgress(status);
    // A run just ended: reload the station, the list and the chart with the new data.
    if (lastFinishedAt !== null && status.finished_at !== lastFinishedAt) reloadStation();
    lastFinishedAt = status.finished_at;
  } catch (err) {
    el("progress").hidden = true;
  }
  statusTimer = setTimeout(pollStatus, busy ? STATUS_POLL_BUSY_MS : STATUS_POLL_IDLE_MS);
}

function onProgressHide() {
  // This run continues in the top bar; the next run shows the card again.
  dismissedRun = currentRun;
  el("progress-overlay").hidden = true;
  el("progress").hidden = false;
}

async function reloadStation() {
  // After a run: its details (measuring height, record length) may have changed.
  const id = state.station;
  try {
    const detail = await getJson(stationPath(id));
    if (id !== state.station) return;  // switched meanwhile
    state.detail = detail;
    renderStationInfo();
  } catch (err) {
    // keep the details we have; the data reload below still runs
  }
  refresh();
}

function kickStatus() {
  // Ask now instead of at the next idle poll (a new station is loading).
  if (statusTimer !== null) clearTimeout(statusTimer);
  pollStatus();
}

// --- Loading ----------------------------------------------------------------

async function refresh() {
  const variable = state.variable;
  const q = `station=${encodeURIComponent(state.station)}&days=${state.days}`
    + `&var=${encodeURIComponent(variable)}`;
  try {
    const [scores, series] = await Promise.all([
      getJson(`scores?${q}`), getJson(`series?${q}&bucket=${state.bucket}`)]);
    if (variable !== state.variable) return;  // switched meanwhile; a newer load runs
    lastScores = scores;
    lastSeries = series;
    syncSelection();
    renderMethod();
    writeUrlState();
  } catch (err) {
    el("ranking").innerHTML = `<tr><td colspan="${headColumns().length + 3}" class="muted">`
      + `${esc(t("ranking.loadFailed", { error: err.message }))}</td></tr>`;
  }
}

// --- Events -----------------------------------------------------------------

function onTrackedChange(event) {
  if (event.target.value) selectStation(event.target.value);
}

function onSearchInput(event) {
  renderSearchResults(event.target.value);
}

function onSearchKey(event) {
  if (event.key === "Escape") closeSearch();
  if (event.key !== "Enter") return;
  const first = searchMatches(event.target.value)[0];
  if (first) selectStation(first.id);
}

function onSearchBlur() {
  el("search-results").hidden = true;
}

function onSearchResultPick(event) {
  event.preventDefault();
  selectStation(event.currentTarget.dataset.station);
}

async function onMarkerClick(event) {
  // A station clicked on the map: show its data, and shrink the large map.
  const wasExpanded = isMapExpanded();
  await selectStation(event.target.stationId);
  if (wasExpanded) collapseMap();  // back to the card, centred on the station
}

function onMapExpand() {
  expandMap();
}

function onMapClose() {
  collapseMap();
}

function onRegionClick(event) {
  fitRegion(event.currentTarget.dataset.region);
}

function onKeyDown(event) {
  if (event.key === "Escape" && isMapExpanded()) collapseMap();
}

function onDaysChange(event) {
  state.days = Number(event.target.value);
  state.zoom = null;
  renderExplain();  // another period: the button may explain again
  refresh();
}

function onVariableTab(event) {
  const id = event.currentTarget.dataset.var;
  if (id === state.variable) return;
  state.variable = id;
  // A sort by a column the new quantity lacks falls back to the ranking.
  if (!sortColumn()) state.sort = { key: null, desc: false };
  renderVariableTabs();
  renderExplain();  // another quantity: the button may explain again
  refresh();
}

function onSortClick(event) {
  // First click sorts the column (best first), the next reverses it.
  const col = columnByKey(event.currentTarget.dataset.sort);
  if (!col) return;
  if (state.sort.key === col.key) state.sort = { key: col.key, desc: !state.sort.desc };
  else state.sort = { key: col.key, desc: Boolean(col.desc) };
  renderRanking();
}

function onBucketClick(event) {
  state.bucket = Number(event.currentTarget.dataset.bucket);
  renderBuckets();
  renderExplain();  // another lead time: the button may explain again
  refresh();
}

function onShowAll() {
  showAll();
}

function onShowNone() {
  showNone();
}

function onToggleAll(event) {
  if (event.target.checked) showAll(); else showNone();
}

function onRowClick(event) {
  // The checkbox and its label toggle on their own (change event).
  if (event.target.closest("label")) return;
  const id = event.currentTarget.dataset.model;
  if (state.hidden.has(id)) state.hidden.delete(id); else state.hidden.add(id);
  syncSelection();
}

function onModelToggle(event) {
  const id = event.target.dataset.model;
  if (event.target.checked) state.hidden.delete(id); else state.hidden.add(id);
  syncSelection();
}

function onViewClick(event) {
  applyView(event.currentTarget.dataset.view);
}

function onChartTab(event) {
  state.chartTab = event.currentTarget.dataset.tab;
  renderChartTabs();
  renderChartTitle();
  redrawChart();
}

function onExplainLocal() {
  if (currentStation()) requestExplain();
}

function onChartWheel(event) {
  const x = boxX(event);
  if (!lastSeries || !inPlot(x)) return;
  event.preventDefault();  // zoom the chart, not scroll the page
  zoomAt(x, Math.exp(event.deltaY * WHEEL_ZOOM_RATE));
  showHover(x);
}

function onChartDown(event) {
  const x = boxX(event);
  if (!lastSeries || !inPlot(x)) return;
  drag = { x, view: viewRange(lastSeries), moved: false };
  el("chart-box").setPointerCapture(event.pointerId);
}

function onChartMove(event) {
  const x = boxX(event);
  if (drag !== null) {
    if (Math.abs(x - drag.x) < DRAG_MIN_PX && !drag.moved) return;
    drag.moved = true;
    el("chart-box").classList.add("dragging");
    hideHover();
    panBy(x - drag.x);
  } else if (inPlot(x) && lastSeries) {
    showHover(x);
  } else if (sciBox !== null) {
    showSciHover(x, boxY(event));
  } else {
    hideHover();
  }
}

function onChartUp(event) {
  if (drag === null) return;
  drag = null;
  el("chart-box").classList.remove("dragging");
  el("chart-box").releasePointerCapture(event.pointerId);
}

function onChartLeave() {
  if (drag === null) hideHover();
}

function onZoomReset() {
  resetZoom();
}

function onThemeToggle() {
  const dark = !isDark();
  document.documentElement.classList.toggle(THEME_DARK_CLASS, dark);
  localStorage.setItem(THEME_STORAGE_KEY, dark ? "dark" : "bright");
  renderThemeToggle();
  syncSelection();  // swatches in the list and legend, and the chart colours
}

function onLanguageChange(event) {
  // Saved for next time; reloading draws every text (map tooltips included) anew.
  localStorage.setItem(LANG_STORAGE_KEY, event.target.value);
  location.reload();
}

function onChartResize() {
  if (lastSeries) renderChart(lastSeries);
}

function takeStationList(body) {
  state.stations = body.stations;
  state.tracked = body.tracked;
  state.regions = body.regions;
  state.buckets = body.lead_buckets_h;
  state.minObs = body.min_obs;
  state.chatAvailable = body.chat_available;
  state.method = body.method;
  for (const v of body.variables) state.variables.set(v.id, v);
  for (const s of state.stations) stationsById.set(s.id, s);
  el("station-search").placeholder =
    t("header.searchPlaceholder", { count: state.stations.length.toLocaleString(lang) });
}

function takeUrlState() {
  // A shared link's selection (checked against what exists), else the
  // stored view and the most recently viewed station.
  const url = readUrlState();
  const days = [...el("days").options].map(optionValue);
  if (url.days && days.includes(url.days)) {
    state.days = url.days;
    el("days").value = String(url.days);
  }
  if (url.bucket && url.bucket >= 1 && url.bucket <= state.buckets.length) state.bucket = url.bucket;
  if (url.variable && state.variables.has(url.variable)) state.variable = url.variable;
  state.view = (url.view || localStorage.getItem(VIEW_STORAGE_KEY)) === VIEW_SCI ? VIEW_SCI : VIEW_EASY;
  return url.station && stationsById.has(url.station) ? url.station : (state.tracked[0] || DEFAULT_STATION);
}

function optionValue(option) {
  return Number(option.value);
}

function wireControls() {
  el("map-expand").addEventListener("click", onMapExpand);
  el("map-close").addEventListener("click", onMapClose);
  document.addEventListener("keydown", onKeyDown);
  el("tracked").addEventListener("change", onTrackedChange);
  const search = el("station-search");
  search.addEventListener("input", onSearchInput);
  search.addEventListener("keydown", onSearchKey);
  search.addEventListener("blur", onSearchBlur);
  el("days").addEventListener("change", onDaysChange);
  el("explain-local").addEventListener("click", onExplainLocal);
  for (const btn of el("view-switch").querySelectorAll("button[data-view]")) {
    btn.addEventListener("click", onViewClick);
  }
  el("copy-link").addEventListener("click", onCopyLink);
  el("csv-scores").addEventListener("click", onCsvScores);
  el("csv-data").addEventListener("click", onCsvData);
  el("zoom-reset").addEventListener("click", onZoomReset);
  el("theme-toggle").addEventListener("click", onThemeToggle);
  el("po-hide").addEventListener("click", onProgressHide);
  el("lang").addEventListener("change", onLanguageChange);
}

async function init() {
  await setUpLanguage();
  takeStationList(await getJson("stations"));
  const initial = takeUrlState();
  initMap(initial);
  renderTrackedSelect();
  renderBuckets();
  renderExplain();
  renderViewSwitch();
  renderChartTabs();
  wireControls();
  wireLayout();
  el("po-wheel").innerHTML = wheelSvg();
  setInterval(onExplainTick, EXPLAIN_TICK_MS);
  renderThemeToggle();
  restoreLeftWidth();
  restoreListHeight();
  pollStatus();
  new ResizeObserver(onChartResize).observe(el("chart-box"));
  selectStation(initial);  // loads its details, then the list and chart
}

function wireLayout() {
  // The splitters and the chart's zoom, drag and hover.
  const splitter = el("splitter");
  splitter.addEventListener("pointerdown", onSplitDown);
  splitter.addEventListener("pointermove", onSplitMove);
  splitter.addEventListener("pointerup", onSplitUp);
  splitter.addEventListener("pointercancel", onSplitUp);
  splitter.addEventListener("keydown", onSplitKey);
  const colSplitter = el("col-splitter");
  colSplitter.addEventListener("pointerdown", onColDown);
  colSplitter.addEventListener("pointermove", onColMove);
  colSplitter.addEventListener("pointerup", onColUp);
  colSplitter.addEventListener("pointercancel", onColUp);
  colSplitter.addEventListener("keydown", onColKey);
  const chartBox = el("chart-box");
  chartBox.addEventListener("pointerdown", onChartDown);
  chartBox.addEventListener("pointermove", onChartMove);
  chartBox.addEventListener("pointerup", onChartUp);
  chartBox.addEventListener("pointercancel", onChartUp);
  chartBox.addEventListener("pointerleave", onChartLeave);
  chartBox.addEventListener("dblclick", onZoomReset);
  // passive: false, or preventDefault() cannot stop the page from scrolling.
  chartBox.addEventListener("wheel", onChartWheel, { passive: false });
}

init();
