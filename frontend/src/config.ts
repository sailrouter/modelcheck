// Every tunable value of the page, with what it is for.

// --- Server -----------------------------------------------------------------
// The API, relative to the page (the page lives under the backend's URL prefix).
export const API_BASE = "api";

// --- Languages -----------------------------------------------------------------
// SailRouter's five languages, each named as it is written in itself.
export const LANGUAGE_NAMES: Record<string, string> = {
  en: "English", de: "Deutsch", fr: "Français", it: "Italiano", es: "Español",
};
export const DEFAULT_LANGUAGE = "en";

// --- Browser storage keys (per browser, never sent anywhere) --------------------
export const LANG_STORAGE_KEY = "modelcheck.lang";
// Also read by the inline script in index.html before the page paints.
export const THEME_STORAGE_KEY = "modelcheck.theme";
export const VIEW_STORAGE_KEY = "modelcheck.view";
// The station opened last, opened again on the next visit.
export const STATION_STORAGE_KEY = "modelcheck.station";
export const SPLIT_STORAGE_KEY = "modelcheck.listHeight";
// The station tab's map height, once dragged.
export const MAP_HEIGHT_STORAGE_KEY = "modelcheck.mapHeight";
// v2: widths saved before the default doubled are not restored.
export const COL_STORAGE_KEY = "modelcheck.leftWidth.v2";
// "1" while the settings pane is collapsed to its strip.
export const SIDEBAR_STORAGE_KEY = "modelcheck.sidebarCollapsed";
// The phone layout's note "best viewed on a tablet or laptop", once hidden.
export const MOBILE_NOTE_STORAGE_KEY = "modelcheck.mobileNoteHidden";

// --- Phone layout -------------------------------------------------------------------------------
// Up to this window width the page shows the phone layout (answer first, settings in a sheet);
// wider windows, tablets included, get the full page.
export const MOBILE_MAX_PX = 700;
// Between the parts of the settings summary in the phone layout's bottom bar: "7 days · 0–24 h · Easy".
export const MOBILE_SEPARATOR = " · ";

// --- Theme and views ----------------------------------------------------------
export const THEME_DARK_CLASS = "dark";
export const THEME_DARK = "dark";
export const THEME_BRIGHT = "bright";
// Easy (main numbers in plain words) and scientific (statistics, charts, method, export).
export const VIEW_EASY = "easy";
export const VIEW_SCI = "sci";
export type View = typeof VIEW_EASY | typeof VIEW_SCI;

// --- Model colours ----------------------------------------------------------------
// Model lines carry no green, which is the measured line's colour. Light:
// Tailwind 500/600s that read on white; dark: their 400s that read on slate.
export const PALETTE_BRIGHT = ["#3b82f6", "#d97706", "#9333ea", "#e11d48", "#0891b2", "#65a30d",
  "#db2777", "#ea580c", "#4f46e5", "#ca8a04", "#475569", "#c026d3", "#0284c7", "#b45309",
  "#7c3aed", "#be123c"];
export const PALETTE_DARK = ["#60a5fa", "#fbbf24", "#c084fc", "#fb7185", "#22d3ee", "#a3e635",
  "#f472b6", "#fb923c", "#818cf8", "#facc15", "#94a3b8", "#e879f9", "#38bdf8", "#f59e0b",
  "#a78bfa", "#fda4af"];
// Scientific view: the Okabe-Ito palette (colour-blind safe), without its
// black (the measured line); beyond its seven colours the lines turn dashed.
export const SCI_PALETTE = ["#E69F00", "#56B4E9", "#009E73", "#D55E00", "#0072B2", "#CC79A7", "#F0E442"];
export const SCI_DASHES = ["", "6 3", "2 3"];
// CSS variables (style.css) holding the chart colours of the active theme.
export const CSS_OBS = "--obs";
export const CSS_OBS_SCI = "--obs-sci";
export const CSS_GRID = "--grid";
export const CSS_TIME_GRID = "--time-grid";
export const CSS_AXIS_TEXT = "--axis-text";
// Below this a floating-point difference counts as zero (rounding in loops of steps).
export const FLOAT_EPSILON = 1e-9;
// Coordinates in the station's facts: 45.218° N (three decimals, about 100 m).
export const COORD_DECIMALS = 3;
// Parts of an ISO time string (2026-12-05T14:00:00.000Z) as [start, end) indexes:
// date and minute, month-day and minute, month-day, hour.
export const ISO_MINUTE: [number, number] = [0, 16];
export const ISO_MONTH_MINUTE: [number, number] = [5, 16];
export const ISO_MONTH_DAY: [number, number] = [5, 10];
export const ISO_HOUR: [number, number] = [11, 13];

// --- Quantities ---------------------------------------------------------------------
// The quantity shown first; every station has it except wave-only platforms,
// which open on their first quantity instead.
export const VAR_WIND = "wind";
// Stations whose data come from Copernicus Marine (server catalogue.SOURCE_COPERNICUS).
export const SOURCE_COPERNICUS = "copernicus";
export const KIND_DIRECTION = "direction";
// Model groups (server variables.GROUP_*): only atmospheric models get the
// temperature-height note in their tooltip.
export const GROUP_ATMOS = "atmos";
// A grid cell closer than this counts as "right at the station".
export const CELL_NEAR_KM = 1;
// The standard anemometer height; others are named in the station facts.
export const STANDARD_HEIGHT_M = 10;
// Direction error: the arrow shows which way the forecast is off on average;
// below TURN_MIN_DEG none.
export const TURN_RIGHT = "↻";
export const TURN_LEFT = "↺";
export const TURN_MIN_DEG = 1;
export const STATUS_OK = "ok";

// --- Ranking ----------------------------------------------------------------------------
export interface Column {
  // ranking.col.<text> in the locale files (name and tooltip).
  text: string;
  // The score field the column sorts by; "sci.mae" reaches into the row's sci numbers.
  key: string;
  // Sort by size, whatever the sign (a bias: closest to zero first).
  abs?: boolean;
  // First click sorts highest first.
  desc?: boolean;
  // Sorted by name, not by number.
  byName?: boolean;
}
export const HEAD_WIND: Column[] = [
  { text: "speedError", key: "mae_kn" },
  { text: "windBias", key: "bias_kn", abs: true },
  { text: "directionError", key: "dir_mae_deg" },
  { text: "gustError", key: "gust_mae_kn" }];
export const HEAD_SCALAR: Column[] = [
  { text: "error", key: "mae" },
  { text: "bias", key: "bias", abs: true }];
export const HEAD_DIRECTION: Column[] = [{ text: "angleError", key: "mae" }];
// Scientific view: error and bias with their 95 % interval, RMSE, correlation
// and skill; the wind adds its direction and gust errors, a direction has no correlation.
export const HEAD_SCI: Column[] = [
  { text: "sciMae", key: "sci.mae" },
  { text: "sciBias", key: "sci.bias", abs: true },
  { text: "rmse", key: "sci.rmse" },
  { text: "corr", key: "sci.r", desc: true },
  { text: "skill", key: "sci.skill", desc: true }];
export const HEAD_SCI_WIND_EXTRA: Column[] = [
  { text: "directionError", key: "dir_mae_deg" },
  { text: "gustError", key: "gust_mae_kn" }];
export const HEAD_SCI_DIRECTION: Column[] = [
  { text: "sciAngle", key: "sci.mae" },
  { text: "sciTurn", key: "sci.bias", abs: true },
  { text: "rmse", key: "sci.rmse" },
  { text: "skill", key: "sci.skill", desc: true }];
export const COL_MODEL: Column = { text: "model", key: "label", byName: true };
export const COL_HOURS: Column = { text: "hours", key: "n_obs", desc: true };
export const COL_HOURS_SCI: Column = { text: "nHours", key: "n_obs", desc: true };
export const SORT_MARK_UP = " ▲";
export const SORT_MARK_DOWN = " ▼";
// Scientific numbers: decimals at most, and the correlation's decimals.
export const SCI_MAX_DECIMALS = 2;
export const CORR_DECIMALS = 2;
export const PERCENT = 100;

// --- Chart card ------------------------------------------------------------------------------
// The time series and (scientific view) the analysis charts.
export const CHART_TAB_TIME = "time";
export const CHART_TABS = [CHART_TAB_TIME, "lead", "scatter", "diurnal", "taylor"] as const;
export type ChartTab = (typeof CHART_TABS)[number];
// The method box's lines, in order (method.<key> in the locale files).
export const METHOD_LINES = ["sources", "matching", "height", "delay", "leadTime", "metrics", "ci",
  "ranks", "skill", "direction", "minHours", "collection"];

// --- Time-series chart ---------------------------------------------------------------------------
// Margins in pixels: the left one fits a label like "1012 hPa" and the rotated axis title.
export const MARGIN = { left: 76, right: 12, top: 10, bottom: 24 };
// Value axis: about this many lines, at 1, 2 or 5 times a power of ten.
export const Y_TICKS_TARGET = 5;
export const NICE_STEPS = [1, 2, 5, 10];
// A direction runs 0-360° with a line every 90°.
export const DIRECTION_MAX_DEG = 360;
export const DIRECTION_STEP_DEG = 90;
// Line widths: the measured line stands out; models as in the app's charts.
export const OBS_LINE_PX = 2.5;
export const MODEL_LINE_PX = 1.5;
// Directions are drawn as dots (a line would jump across north).
export const DOT_RADIUS_MODEL_PX = 1.8;
export const DOT_RADIUS_OBS_PX = 2.6;
export const MINUTE_S = 60;
export const HOUR_S = 3600;
export const DAY_S = 86400;
export const MS_PER_S = 1000;
// Time axis: the first step (seconds) that gives at most MAX_TIME_TICKS lines.
export const TIME_TICK_STEPS_S = [3 * HOUR_S, 6 * HOUR_S, 12 * HOUR_S, DAY_S, 2 * DAY_S, 7 * DAY_S];
export const MAX_TIME_TICKS = 10;
// Mouse-wheel zoom: each wheel unit changes the window by this rate,
// exponentially; never narrower than ZOOM_MIN_SPAN_S. A drag shorter than
// DRAG_MIN_PX is a plain click.
export const WHEEL_ZOOM_RATE = 0.0015;
export const ZOOM_MIN_SPAN_S = 3 * HOUR_S;
export const DRAG_MIN_PX = 3;
// Two fingers closer than this count as this far apart, so a pinch never divides by almost nothing.
export const PINCH_MIN_PX = 10;
// Hover: a measurement this close to the hour under the cursor is shown; the
// value box sits this far right of the cursor (left near the edge).
export const HOVER_MATCH_S = 20 * 60;
export const TIP_OFFSET_PX = 12;
export const AXIS_FONT_PX = 11;
// Axis label offsets from the plot (pixels).
export const TICK_LABEL_GAP_PX = 6;
export const AXIS_TITLE_X_PX = 12;

// --- Analysis charts (scientific view) -------------------------------------------------------------
export const SCI_MARGIN = { left: 64, right: 16, top: 14, bottom: 42 };
// A measurement belongs to a forecast hour when it lies this close to it.
export const PAIR_TOLERANCE_S = 10 * 60;
// Lead-time chart: models spread sideways by up to this much so their error
// bars do not hide each other; cap width of the bars, point size.
export const LEAD_SPREAD_PX = 14;
export const ERRORBAR_CAP_PX = 3;
export const POINT_RADIUS_PX = 3;
export const SCATTER_RADIUS_PX = 2;
export const SCATTER_OPACITY = 0.55;
// Daily cycle: an hour of day needs this many values to be drawn.
export const DIURNAL_MIN_VALUES = 2;
export const HOURS_PER_DAY = 24;
export const DIURNAL_TICK_STEP_H = 3;
export const DEG_PER_HOUR = 15;
// Taylor diagram: radial axis (spread / measured spread) up to at least this,
// correlation lines at these values, rings of equal centred error.
export const TAYLOR_MIN_EXTENT = 1.5;
export const TAYLOR_EXTENT_MARGIN = 1.1;
export const TAYLOR_R_TICKS = [0, 0.2, 0.4, 0.6, 0.8, 0.9, 0.95, 0.99];
export const TAYLOR_RMS_RINGS = [0.5, 1, 1.5];
export const TAYLOR_POINT_RADIUS_PX = 5;
// Where the correlation axis title sits, as shares of the diagram radius.
export const TAYLOR_CORR_LABEL = { x: 0.78, y: 0.84 };
// Hover: a point is picked when the pointer is this close; ring around it.
export const HOVER_PICK_PX = 12;
export const SCI_MARK_RADIUS_PX = 6;
// Axis label offsets of the analysis charts (pixels).
export const SCI_TICK_GAP_PX = 16;
export const SCI_AXIS_TITLE_PX = 14;

// --- Station map (MapLibre, OpenStreetMap raster tiles) ------------------------------------------
export const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
export const TILE_ATTRIBUTION = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
export const TILE_SIZE_PX = 256;
export const TILE_MAX_ZOOM = 19;
// Satellite background: EOxCloudless 2016 by EOX (Sentinel-2 mosaic, about
// 10 m). The 2016 layer is CC BY 4.0, which EOX allows as a basemap on
// commercial websites, free and without a key, with this credit and its links
// (the 2018 and later layers are non-commercial only). To change provider,
// change these three values.
export const SATELLITE_TILE_URL =
  "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg";
export const SATELLITE_ATTRIBUTION =
  'EOxCloudless <a href="https://cloudless.eox.at">cloudless.eox.at</a> by '
  + '<a href="https://eox.at">EOX IT Services GmbH</a> (Contains modified Copernicus Sentinel data 2016 &amp; 2017), '
  + '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>';
// The mosaic's own detail ends here (about 7 m per pixel at 45° N); closer in,
// MapLibre enlarges these tiles instead of asking for more.
export const SATELLITE_MAX_ZOOM = 14;
// The map backgrounds on offer (map.background.<name> in the locale files),
// the first one the default; the choice is kept per browser.
const BACKGROUND_STREETS = "streets";
export const BACKGROUND_SATELLITE = "satellite";
export const BACKGROUNDS = [BACKGROUND_STREETS, BACKGROUND_SATELLITE] as const;
export type Background = (typeof BACKGROUNDS)[number];
export const BACKGROUND_STORAGE_KEY = "modelcheck.mapBackground";
// The small map zooms close to a coastal station and wider round a buoy (its
// span says which); the large map fits one region, or the whole world.
export const MAP_ZOOM_COAST = 11;
export const MAP_ZOOM_WIDE = 6;
// A click on the small map opens the large one centred on the station at
// this zoom, so the stations around it show too.
export const MAP_ZOOM_FOCUS = 7;
export const MAP_WIDE_SPAN_DEG = 0.5;
export const MAP_FIT_PADDING_PX = 40;
// Before the station is known: the whole world, centred a little north.
export const MAP_START = { center: [0, 30] as [number, number], zoom: 1 };
// The MapLibre style specification version the base style is written in.
export const MAP_STYLE_VERSION = 8;
// "Map of all stations" opens on the station's sea area; without one, the world.
export const MAP_REGION_ALL = "All";
export const WORLD_BOUNDS: [[number, number], [number, number]] = [[-180, -70], [180, 80]];
// Dark theme: the tiles' brightness inverted (min above max), turned round
// the colour wheel back to blue sea, and slightly greyed.
export const DARK_TILES = { brightnessMin: 0.9, brightnessMax: 0.08, hueRotate: 180, saturation: -0.3 };
// Station markers: one fill colour per kind ("moored" is a Copernicus Marine
// buoy or platform, so those show green); tracked stations get a dark ring,
// the selected one is larger and orange.
export const MARKER_FILL: Record<string, string> = {
  airport: "#64748b", buoy: "#0891b2", fixed: "#7c3aed", oilrig: "#b45309", moored: "#16a34a",
};
export const MARKER_KINDS = ["airport", "buoy", "fixed", "oilrig", "moored"];
// A kind not in MARKER_FILL.
export const MARKER_FILL_OTHER = "#64748b";
export const MARKER_OPACITY = 0.9;
// The data providers (server catalogue.SOURCE_*), each a switch on the large
// map (map.source.<name> in the locale files).
export const MAP_SOURCES = ["metar", "ndbc", "copernicus"];
// The kinds and providers switched off on the map, kept per browser.
export const MAP_HIDDEN_KINDS_KEY = "modelcheck.mapHiddenKinds";
export const MAP_HIDDEN_SOURCES_KEY = "modelcheck.mapHiddenSources";
export const MARKER_BASE = { radius: 4, stroke: "#ffffff", width: 1 };
export const MARKER_TRACKED = { radius: 6, stroke: "#0f172a", width: 2 };
export const MARKER_SELECTED = { radius: 9, stroke: "#ffffff", width: 3, fill: "#ea580c" };
// A soft orange halo round the selected station, so it stands out among many.
export const MARKER_HALO = { radius: 20, fill: "#ea580c", opacity: 0.25 };

// --- Header --------------------------------------------------------------------------------------------
// Station search: results shown at most, and the shortest query searched.
export const SEARCH_MAX_RESULTS = 30;
export const SEARCH_MIN_CHARS = 2;
// Periods offered (days); the first selection.
export const PERIOD_DAYS = [3, 7, 14, 30];
export const DEFAULT_DAYS = 7;
// Opened for a new visitor (no station in the link, none remembered in this browser):
// St Barthélemy airport, where all models have their data. Each opening marks it
// viewed, so it stays collected.
export const DEFAULT_STATION = "TFFJ";

// --- Layout -----------------------------------------------------------------------------------------------
// List/chart splitter: the list never smaller than SPLIT_MIN_LIST_PX, the chart
// card never smaller than SPLIT_MIN_CHART_PX; arrow keys move it by SPLIT_KEY_STEP_PX.
export const SPLIT_MIN_LIST_PX = 130;
export const SPLIT_MIN_CHART_PX = 200;
// The left pane's tabs (pane.<name> in the locale files): the station (map and
// position) first, its local situation second.
export const PANE_STATION = "station";
export const PANE_EXPLAIN = "explain";
export const PANE_TABS = [PANE_STATION, PANE_EXPLAIN] as const;
// Map/text splitter in the station tab: the map never lower than the first,
// the text below it keeps at least the second.
export const SPLIT_MIN_MAP_PX = 120;
export const SPLIT_MIN_INFO_PX = 60;
export type PaneTab = (typeof PANE_TABS)[number];
export const SPLIT_KEY_STEP_PX = 24;
// Left/right splitter: the left pane stays between these widths, the right
// pane never narrower than the last.
export const COL_MIN_LEFT_PX = 260;
export const COL_MAX_LEFT_PX = 1100;
export const COL_MIN_RIGHT_PX = 480;
export const COL_DEFAULT_LEFT_PX = 720;

// --- Download progress --------------------------------------------------------------------------------
// Asked this often while the server is loading, this often when it is idle.
export const STATUS_POLL_BUSY_MS = 1500;
export const STATUS_POLL_IDLE_MS = 20000;
// The "Recently viewed" list (stations anyone opened last) is asked again this often.
export const RECENT_POLL_MS = 30000;
// A view this recent reads "now" in that list.
export const RECENT_NOW_S = 60;

// --- SR.Intelligence -----------------------------------------------------------------------------------
// Steps shown while an explanation is written, with when each begins (ms
// after the request): the server answers in one go, so they are paced by time.
export const EXPLAIN_STEPS = [
  { key: "local", atMs: 0 },
  { key: "numbers", atMs: 1200 },
  { key: "calculating", atMs: 2600 },
  { key: "reasoning", atMs: 4500 },
];
export const EXPLAIN_TICK_MS = 400;
export const EXPLAIN_DONE_MARK = "✓";
export const CHAT_FAILED = "chat_failed";
export const CHAT_UNAVAILABLE = "chat_unavailable";
// The server refused a station load: too many asked for by this browser (server errors.RATE_LIMITED).
export const RATE_LIMITED = "rate_limited";
// Loading indicator: a turning steering wheel in the text colour.
export const WHEEL_SIZE_PX = 20;
export const WHEEL_SPIN_MS = 1800;

// --- Pages ------------------------------------------------------------------------------------------
// The comparison at <base>, the about page at <base>about.
export const PAGE_MAIN = "main";
export const PAGE_ABOUT = "about";
export type Page = typeof PAGE_MAIN | typeof PAGE_ABOUT;
// The about page's links and its list of data sources (text: about.sources.<key>).
export const SAILROUTER_URL = "https://sailrouter.ai";
// The same address as written out for reading.
export const SAILROUTER_HOST = "sailrouter.ai";
export const SOURCE_CODE_URL = "https://github.com/sailrouter/modelcheck";
export const PUBLISHER = "anares.ai GmbH";
// Named on the about page ("Who makes it") as founder and developer.
export const AUTHOR = "Jürgen Schmidt";
export const PRODUCT = "SailRouter";
// This app's name in the header's link to the about page ("Learn about SR.ModelCheck").
export const APP_BRAND = "SR.ModelCheck";
// The footer's line: © SailRouter 2026.
export const COPYRIGHT_YEAR = 2026;
export const DATA_SOURCES: { key: string; name: string; url?: string }[] = [
  { key: "metar", name: "aviationweather.gov (NOAA)", url: "https://aviationweather.gov/" },
  { key: "ndbc", name: "NOAA NDBC", url: "https://www.ndbc.noaa.gov/" },
  { key: "copernicus", name: "Copernicus Marine Service", url: "https://marine.copernicus.eu/" },
  { key: "openMeteo", name: "Open-Meteo", url: "https://open-meteo.com/" },
  { key: "weatherNext", name: "Google WeatherNext 3" },
  { key: "osm", name: "OpenStreetMap", url: "https://www.openstreetmap.org/copyright" },
  { key: "eox", name: "EOxCloudless (EOX)", url: "https://cloudless.eox.at" },
  { key: "maplibre", name: "MapLibre GL JS", url: "https://maplibre.org/" },
  { key: "gshhg", name: "GSHHG", url: "https://www.soest.hawaii.edu/pwessel/gshhg/" },
];
// The about page's measurement networks, in this order (text: about.networks.<key>).
export const ABOUT_NETWORKS: { key: string; name: string }[] = [
  { key: "metar", name: "METAR (NOAA Aviation Weather Center)" },
  { key: "ndbc", name: "NOAA NDBC" },
  { key: "copernicus", name: "Copernicus Marine Service" },
  { key: "forecasts", name: "Open-Meteo" },
];
// The about page's known limitations, in this order (about.limits.<key>.title and .text).
export const ABOUT_LIMITS = [
  "gaps", "late", "silent", "partial", "shortRecord", "heights", "airports", "grid", "calm", "recent", "pastOnly",
];
// Shown in a limitation's number while the method is not loaded yet.
export const ABOUT_UNKNOWN = "?";
// The about page's tabs, in this order (label: about.tab.<name>); the first opens first.
export const ABOUT_TABS = ["overview", "science", "sources", "networks", "limits", "opensource", "sailrouter"] as const;
export type AboutTab = (typeof ABOUT_TABS)[number];
// A headed part of an about tab (AboutParts.vue): <base>.<key>.title and .text; a part with
// items lists them below its text (<base>.<key>.items.<item>.title and .text).
export interface AboutPart { key: string; items?: string[] }
// The overview tab, part by part (about.overview.*).
export const ABOUT_OVERVIEW: AboutPart[] = [
  { key: "why" },
  { key: "models", items: ["global", "regional", "waves"] },
  { key: "use", items: ["station", "period", "lead", "view"] },
  { key: "reading", items: ["rank", "error", "bias", "direction", "hours", "chart"] },
  { key: "views" },
  { key: "intelligence" },
  { key: "share" },
];
// The open-source project on GitHub, part by part (about.opensource.*).
export const ABOUT_OPENSOURCE: AboutPart[] = [
  { key: "repo", items: ["backend", "frontend", "tools", "tests"] },
  { key: "stack" },
  { key: "run", items: ["needs", "start", "keys"] },
  { key: "contribute" },
  { key: "licence" },
];
// The scientific view explained, part by part (about.science.*).
export const ABOUT_SCIENCE: AboutPart[] = [
  { key: "compared" },
  { key: "measures", items: ["mae", "bias", "rmse", "r", "skill", "direction"] },
  { key: "ci" },
  { key: "ranks" },
  { key: "minimum" },
  { key: "charts", items: ["time", "lead", "scatter", "diurnal", "taylor"] },
  { key: "export" },
];

// --- Sharing ------------------------------------------------------------------------------------------
// Address parameters for the selection (?station=&var=&days=&lead=&view=).
export const URL_STATION = "station";
export const URL_VAR = "var";
export const URL_DAYS = "days";
export const URL_LEAD = "lead";
export const URL_VIEW = "view";
export const CSV_MIME = "text/csv;charset=utf-8";
// Numbers written to CSV keep this many decimals at most.
export const CSV_DECIMALS = 4;
export const CSV_FILE_PREFIX = "modelcheck";
