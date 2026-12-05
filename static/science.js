// Model check, scientific view: the analysis charts (error over lead time,
// scatter forecast vs measured, daily cycle of the error, Taylor diagram).
// Plain script, loaded before app.js and using its helpers (t, esc, state,
// colorFor, dashFor, obsColor, cssColor, pointValue, currentVar, niceStep …)
// at draw time. Everything is drawn from data the page already has:
// lastScores (all lead buckets) and lastSeries (the chosen bucket's hours).

"use strict";

// Plot margins: room for tick labels and the rotated axis title.
const SCI_MARGIN = { left: 64, right: 16, top: 14, bottom: 42 };
const SCI_FONT_PX = 11;
// A measurement belongs to a forecast hour when it lies this close to it.
const PAIR_TOLERANCE_S = 10 * 60;
// Lead-time chart: points of different models spread sideways by up to this
// much, so their error bars do not hide each other; cap width of the bars.
const LEAD_SPREAD_PX = 14;
const ERRORBAR_CAP_PX = 3;
const POINT_RADIUS_PX = 3;
const SCATTER_RADIUS_PX = 2;
const SCATTER_OPACITY = 0.55;
// Daily cycle: an hour of day needs this many values to be drawn.
const DIURNAL_MIN_VALUES = 2;
const HOURS_PER_DAY = 24;
const DIURNAL_TICK_STEP_H = 3;
// Taylor diagram: radial axis (standard deviation divided by the measured
// one) up to at least this, correlation lines at these values.
const TAYLOR_MIN_EXTENT = 1.5;
const TAYLOR_R_TICKS = [0, 0.2, 0.4, 0.6, 0.8, 0.9, 0.95, 0.99];
const TAYLOR_RMS_RINGS = [0.5, 1, 1.5];
const TAYLOR_POINT_RADIUS_PX = 5;
// Hover: a point is picked when the pointer is this close to it.
const HOVER_PICK_PX = 12;

// What the chart on screen drew, for the hover (set by each chart, null
// when it drew only a note): {tab, fr, …the chart's own data}.
let sciHover = null;

// --- Data -------------------------------------------------------------------

function measuredByHour(series) {
  // Each full hour's measurement: the report nearest the hour, within the tolerance.
  const out = new Map();
  for (const o of series.observations) {
    const value = pointValue(o);
    if (value === null || value === undefined) continue;
    const hour = Math.round(o.t / HOUR_S) * HOUR_S;
    const off = Math.abs(o.t - hour);
    if (off > PAIR_TOLERANCE_S) continue;
    const seen = out.get(hour);
    if (!seen || off < seen.off) out.set(hour, { value, off });
  }
  return out;
}

function modelPairs(series, modelId, measured) {
  // [{t, f, o}]: the model's forecast and the measurement of the same hour.
  const out = [];
  for (const p of series.models[modelId] || []) {
    const f = pointValue(p);
    const m = measured.get(p.t);
    if (f !== null && f !== undefined && m) out.push({ t: p.t, f, o: m.value });
  }
  return out;
}

function shownModels(series) {
  const out = [];
  for (const id of Object.keys(series.models)) if (!state.hidden.has(id)) out.push(id);
  return out;
}

function isDirection() {
  return currentVar().kind === KIND_DIRECTION;
}

function signedError(f, o) {
  // Forecast minus measured; for a direction the turn, + clockwise.
  return isDirection() ? ((f - o + 540) % 360) - 180 : f - o;
}

function meanOf(values) {
  let sum = 0;
  for (const v of values) sum += v;
  return sum / values.length;
}

function stdOf(values) {
  const m = meanOf(values);
  let sum = 0;
  for (const v of values) sum += (v - m) * (v - m);
  return Math.sqrt(sum / values.length);
}

function correlation(xs, ys) {
  const mx = meanOf(xs);
  const my = meanOf(ys);
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  for (let i = 0; i < xs.length; i++) {
    sxy += (xs[i] - mx) * (ys[i] - my);
    sxx += (xs[i] - mx) ** 2;
    syy += (ys[i] - my) ** 2;
  }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
}

// --- Drawing helpers ----------------------------------------------------------

function frame(width, height) {
  return {
    width, height,
    left: SCI_MARGIN.left, top: SCI_MARGIN.top,
    w: Math.max(1, width - SCI_MARGIN.left - SCI_MARGIN.right),
    h: Math.max(1, height - SCI_MARGIN.top - SCI_MARGIN.bottom),
    axis: cssColor("--axis-text"), grid: cssColor("--grid"),
  };
}

function niceAxis(lo, hi, fromZero) {
  // {min, max, step} covering [lo, hi] with about five round steps.
  const low = fromZero ? Math.min(0, lo) : lo;
  const step = niceStep(hi - low);
  const min = Math.floor(low / step) * step;
  return { min, max: Math.max(Math.ceil(hi / step) * step, min + step), step };
}

function px(fr, axis, value, vertical) {
  // A value's pixel position on the plot's horizontal or vertical axis.
  const share = (value - axis.min) / (axis.max - axis.min);
  return vertical ? fr.top + fr.h - share * fr.h : fr.left + share * fr.w;
}

function textSvg(x, y, text, fr, anchor, extra) {
  return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" fill="${fr.axis}" font-size="${SCI_FONT_PX}" `
    + `text-anchor="${anchor}" ${extra || ""}>${esc(text)}</text>`;
}

function gridY(fr, axis) {
  // Horizontal lines and their labels along the left edge.
  let svg = "";
  const n = Math.round((axis.max - axis.min) / axis.step);
  const decimals = stepDecimals(axis.step);
  for (let i = 0; i <= n; i++) {
    const v = axis.min + i * axis.step;
    const y = px(fr, axis, v, true);
    svg += `<line x1="${fr.left}" x2="${fr.left + fr.w}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${fr.grid}"/>`;
    svg += textSvg(fr.left - 6, y + 4, v.toFixed(decimals), fr, "end");
  }
  return svg;
}

function axisTitles(fr, xTitle, yTitle) {
  const yMid = fr.top + fr.h / 2;
  return textSvg(fr.left + fr.w / 2, fr.height - 6, xTitle, fr, "middle")
    + textSvg(14, yMid, yTitle, fr, "middle", `transform="rotate(-90 14 ${yMid.toFixed(1)})"`);
}

function noteSvg(fr, text) {
  return textSvg(fr.width / 2, fr.height / 2, text, fr, "middle");
}

function unitTitle(name) {
  // "Wind speed error [kn]" style axis title in the page language.
  return `${name} [${currentVar().unit}]`;
}

function lineSvg(points, color, dash, width) {
  if (points.length < 2) return "";
  let d = "";
  for (const [x, y] of points) d += `${x.toFixed(1)},${y.toFixed(1)} `;
  const dashAttr = dash ? ` stroke-dasharray="${dash}"` : "";
  return `<polyline points="${d}" fill="none" stroke="${color}" stroke-width="${width}"${dashAttr} stroke-linejoin="round"/>`;
}

// --- Error over lead time --------------------------------------------------

function leadPoints(scores, modelId) {
  // [{i, mae, ci, n}] for every lead bucket where the model has a score.
  const out = [];
  for (let i = 0; i < scores.buckets.length; i++) {
    for (const row of scores.buckets[i].models) {
      if (row.model === modelId && row.status === "ok" && row.sci) {
        out.push({ i, mae: row.sci.mae, ci: row.sci.mae_ci || 0, n: row.n_obs });
      }
    }
  }
  return out;
}

function leadAxis(scores, models) {
  let hi = 0;
  for (const id of models) for (const p of leadPoints(scores, id)) hi = Math.max(hi, p.mae + p.ci);
  return niceAxis(0, hi || 1, true);
}

function leadX(fr, n, i, offset) {
  return fr.left + ((i + 0.5) / n) * fr.w + offset;
}

function leadModelSvg(fr, axis, scores, id, offset) {
  const n = scores.buckets.length;
  const color = colorFor(id);
  const points = leadPoints(scores, id);
  const xy = [];
  for (const p of points) xy.push([leadX(fr, n, p.i, offset), px(fr, axis, p.mae, true)]);
  let svg = lineSvg(xy, color, dashFor(id), MODEL_LINE_PX);
  for (const p of points) {
    const x = leadX(fr, n, p.i, offset);
    const y0 = px(fr, axis, p.mae - p.ci, true);
    const y1 = px(fr, axis, p.mae + p.ci, true);
    svg += `<path d="M${x} ${y0} V${y1} M${x - ERRORBAR_CAP_PX} ${y0} H${x + ERRORBAR_CAP_PX} `
      + `M${x - ERRORBAR_CAP_PX} ${y1} H${x + ERRORBAR_CAP_PX}" stroke="${color}" fill="none"/>`;
    svg += `<circle cx="${x}" cy="${px(fr, axis, p.mae, true)}" r="${POINT_RADIUS_PX}" fill="${color}"/>`;
  }
  return svg;
}

function leadChartSvg(scores, series, width, height) {
  const fr = frame(width, height);
  const models = shownModels(series);
  if (!scores || !models.length) return noteSvg(fr, t("sci.noData"));
  const axis = leadAxis(scores, models);
  const n = scores.buckets.length;
  let svg = gridY(fr, axis);
  for (let i = 0; i < n; i++) {
    const b = scores.buckets[i];
    svg += textSvg(leadX(fr, n, i, 0), fr.top + fr.h + 16, `${b.lead_from_h}–${b.lead_to_h}`, fr, "middle");
  }
  // Models side by side within each bucket, so their error bars stay apart.
  const step = models.length > 1 ? (2 * LEAD_SPREAD_PX) / (models.length - 1) : 0;
  for (let k = 0; k < models.length; k++) {
    svg += leadModelSvg(fr, axis, scores, models[k], step ? -LEAD_SPREAD_PX + k * step : 0);
  }
  sciHover = { tab: "lead", fr, n, scores, models };
  return svg + axisTitles(fr, t("sci.leadAxis"), unitTitle(t("sci.maeAxis")));
}

// --- Scatter forecast vs measured ---------------------------------------------

function scatterExtent(series, models, measured) {
  let lo = Infinity;
  let hi = -Infinity;
  for (const id of models) {
    for (const p of modelPairs(series, id, measured)) {
      lo = Math.min(lo, p.f, p.o);
      hi = Math.max(hi, p.f, p.o);
    }
  }
  return lo <= hi ? [lo, hi] : null;
}

function scatterChartSvg(series, width, height) {
  const fr = frame(width, height);
  if (isDirection()) return noteSvg(fr, t("sci.notForDirection"));
  const measured = measuredByHour(series);
  const models = shownModels(series);
  const extent = scatterExtent(series, models, measured);
  if (!extent) return noteSvg(fr, t("sci.noData"));
  // The same scale on both axes, in a square, so the 1:1 line is the diagonal.
  const side = Math.min(fr.w, fr.h);
  fr.left += (fr.w - side) / 2;
  fr.w = side;
  fr.h = side;
  const axis = niceAxis(extent[0], extent[1], currentVar().from_zero);
  let svg = gridY(fr, axis) + scatterXTicks(fr, axis) + diagonalSvg(fr, axis);
  const points = [];
  for (const id of models) {
    for (const p of modelPairs(series, id, measured)) {
      const x = px(fr, axis, p.o, false);
      const y = px(fr, axis, p.f, true);
      points.push({ x, y, id, t: p.t, f: p.f, o: p.o });
      svg += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" `
        + `r="${SCATTER_RADIUS_PX}" fill="${colorFor(id)}" fill-opacity="${SCATTER_OPACITY}"/>`;
    }
  }
  sciHover = { tab: "scatter", fr, points };
  return svg + axisTitles(fr, unitTitle(t("sci.measuredAxis")), unitTitle(t("sci.forecastAxis")));
}

function scatterXTicks(fr, axis) {
  let svg = "";
  const n = Math.round((axis.max - axis.min) / axis.step);
  for (let i = 0; i <= n; i++) {
    const v = axis.min + i * axis.step;
    const x = px(fr, axis, v, false);
    svg += `<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${fr.top}" y2="${fr.top + fr.h}" stroke="${fr.grid}"/>`;
    svg += textSvg(x, fr.top + fr.h + 16, v.toFixed(stepDecimals(axis.step)), fr, "middle");
  }
  return svg;
}

function diagonalSvg(fr, axis) {
  // The 1:1 line: a forecast on it was exactly right.
  return `<line x1="${px(fr, axis, axis.min, false)}" y1="${px(fr, axis, axis.min, true)}" `
    + `x2="${px(fr, axis, axis.max, false)}" y2="${px(fr, axis, axis.max, true)}" `
    + `stroke="${obsColor()}" stroke-dasharray="4 3"/>`;
}

// --- Daily cycle of the error ------------------------------------------------------

function solarHour(time) {
  // Local solar hour at the station (UTC shifted by longitude / 15°).
  const s = currentStation();
  const lon = s ? s.lon : 0;
  const hour = new Date(time * 1000).getUTCHours() + lon / 15;
  return ((Math.floor(hour) % HOURS_PER_DAY) + HOURS_PER_DAY) % HOURS_PER_DAY;
}

function diurnalMeans(series, id, measured) {
  // Mean signed error per solar hour of day (null where too few values).
  const buckets = [];
  for (let h = 0; h < HOURS_PER_DAY; h++) buckets.push([]);
  for (const p of modelPairs(series, id, measured)) buckets[solarHour(p.t)].push(signedError(p.f, p.o));
  const out = [];
  for (const values of buckets) out.push(values.length >= DIURNAL_MIN_VALUES ? meanOf(values) : null);
  return out;
}

function diurnalLineSvg(fr, axis, id, means) {
  const points = [];
  for (let h = 0; h < HOURS_PER_DAY; h++) {
    if (means[h] === null) continue;
    points.push([fr.left + ((h + 0.5) / HOURS_PER_DAY) * fr.w, px(fr, axis, means[h], true)]);
  }
  return lineSvg(points, colorFor(id), dashFor(id), MODEL_LINE_PX);
}

function diurnalChartSvg(series, width, height) {
  const fr = frame(width, height);
  const measured = measuredByHour(series);
  const models = shownModels(series);
  const means = [];
  for (const id of models) means.push(diurnalMeans(series, id, measured));
  let lim = 0;
  for (const m of means) for (const v of m) if (v !== null) lim = Math.max(lim, Math.abs(v));
  if (!lim) return noteSvg(fr, t("sci.noData"));
  const axis = niceAxis(-lim, lim, false);
  let svg = gridY(fr, axis) + diurnalXTicks(fr);
  const zero = px(fr, axis, 0, true);
  svg += `<line x1="${fr.left}" x2="${fr.left + fr.w}" y1="${zero}" y2="${zero}" stroke="${obsColor()}"/>`;
  for (let k = 0; k < models.length; k++) svg += diurnalLineSvg(fr, axis, models[k], means[k]);
  sciHover = { tab: "diurnal", fr, models, means };
  return svg + axisTitles(fr, t("sci.solarHourAxis"), unitTitle(t("sci.biasAxis")));
}

function diurnalXTicks(fr) {
  let svg = "";
  for (let h = 0; h <= HOURS_PER_DAY; h += DIURNAL_TICK_STEP_H) {
    const x = fr.left + (h / HOURS_PER_DAY) * fr.w;
    svg += `<line x1="${x}" x2="${x}" y1="${fr.top}" y2="${fr.top + fr.h}" stroke="${fr.grid}"/>`;
    svg += textSvg(x, fr.top + fr.h + 16, `${String(h % HOURS_PER_DAY).padStart(2, "0")}h`, fr, "middle");
  }
  return svg;
}

// --- Taylor diagram ----------------------------------------------------------------

function taylorStats(series, models, measured) {
  // Per model: spread relative to the measured spread, and correlation.
  const out = [];
  for (const id of models) {
    const pairs = modelPairs(series, id, measured);
    if (pairs.length < DIURNAL_MIN_VALUES * HOURS_PER_DAY) continue;
    const fs = pairs.map(pairForecast);
    const os = pairs.map(pairMeasured);
    const so = stdOf(os);
    const r = correlation(fs, os);
    if (so > 0 && r !== null) out.push({ id, ratio: stdOf(fs) / so, r, n: pairs.length });
  }
  return out;
}

function pairForecast(p) {
  return p.f;
}

function pairMeasured(p) {
  return p.o;
}

function taylorGeometry(fr, extent) {
  // Origin at the bottom left; the quarter circle fills the plot.
  const radius = Math.min(fr.w, fr.h);
  return { x0: fr.left, y0: fr.top + radius, radius, extent };
}

function taylorXY(g, ratio, r) {
  const angle = Math.acos(Math.max(0, Math.min(1, r)));
  const dist = (ratio / g.extent) * g.radius;
  return [g.x0 + dist * Math.cos(angle), g.y0 - dist * Math.sin(angle)];
}

function taylorFrameSvg(fr, g) {
  let svg = "";
  const step = niceStep(g.extent);
  for (let s = step; s <= g.extent + 1e-9; s += step) {
    const rad = (s / g.extent) * g.radius;
    svg += `<path d="M${g.x0 + rad} ${g.y0} A${rad} ${rad} 0 0 0 ${g.x0} ${g.y0 - rad}" fill="none" stroke="${fr.grid}"/>`;
    svg += textSvg(g.x0 + rad, g.y0 + 16, s.toFixed(stepDecimals(step)), fr, "middle");
  }
  for (const r of TAYLOR_R_TICKS) {
    const [x, y] = taylorXY(g, g.extent, r);
    svg += `<line x1="${g.x0}" y1="${g.y0}" x2="${x}" y2="${y}" stroke="${fr.grid}"/>`;
    svg += textSvg(x + 4, y - 2, String(r), fr, "start");
  }
  return svg;
}

function taylorRmsSvg(fr, g) {
  // Rings of equal centred error around the measurement (1, 0).
  const [cx, cy] = taylorXY(g, 1, 1);
  let svg = "";
  for (const ring of TAYLOR_RMS_RINGS) {
    svg += `<circle cx="${cx}" cy="${cy}" r="${(ring / g.extent) * g.radius}" fill="none" `
      + `stroke="${fr.grid}" stroke-dasharray="3 3"/>`;
  }
  return `<clipPath id="taylor-clip"><path d="M${g.x0} ${g.y0} h${g.radius} A${g.radius} ${g.radius} 0 0 0 `
    + `${g.x0} ${g.y0 - g.radius} Z"/></clipPath><g clip-path="url(#taylor-clip)">${svg}</g>`;
}

function taylorChartSvg(series, width, height) {
  const fr = frame(width, height);
  if (isDirection()) return noteSvg(fr, t("sci.notForDirection"));
  const points = taylorStats(series, shownModels(series), measuredByHour(series));
  if (!points.length) return noteSvg(fr, t("sci.noData"));
  let extent = TAYLOR_MIN_EXTENT;
  for (const p of points) extent = Math.max(extent, p.ratio * 1.1);
  const g = taylorGeometry(fr, extent);
  let svg = taylorFrameSvg(fr, g) + taylorRmsSvg(fr, g);
  const [ox, oy] = taylorXY(g, 1, 1);
  svg += `<circle cx="${ox}" cy="${oy}" r="${TAYLOR_POINT_RADIUS_PX}" fill="${obsColor()}"/>`;
  // The measurement itself is a pickable point too (id null).
  const picks = [{ x: ox, y: oy, id: null, ratio: 1, r: 1, n: null }];
  for (const p of points) {
    const [x, y] = taylorXY(g, p.ratio, p.r);
    picks.push({ x, y, id: p.id, ratio: p.ratio, r: p.r, n: p.n });
    svg += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${TAYLOR_POINT_RADIUS_PX}" fill="${colorFor(p.id)}"/>`;
  }
  sciHover = { tab: "taylor", fr, points: picks };
  return svg + textSvg(g.x0 + g.radius / 2, fr.height - 6, t("sci.taylorStdAxis"), fr, "middle")
    + textSvg(g.x0 + g.radius * 0.78, g.y0 - g.radius * 0.84, t("sci.taylorCorrAxis"), fr, "start");
}

// --- Hover -------------------------------------------------------------------------------

function inFrame(fr, x, y) {
  return x >= fr.left && x <= fr.left + fr.w && y >= fr.top && y <= fr.top + fr.h;
}

function nearestPick(points, x, y) {
  // The drawn point closest to the pointer, if within HOVER_PICK_PX.
  let best = null;
  let bestD = HOVER_PICK_PX;
  for (const p of points) {
    const d = Math.hypot(p.x - x, p.y - y);
    if (d <= bestD) {
      best = p;
      bestD = d;
    }
  }
  return best;
}

function tipHead(text) {
  return `<div class="tip-time">${esc(text)}</div>`;
}

function tipRow(id, text) {
  // A model's line: its colour, name and `text` (already HTML).
  return `<div>${swatchHtml(id)}${esc(labelFor(id))} ${text}</div>`;
}

function measuredRow(text) {
  return `<div><span class="swatch" style="background:${obsColor()}"></span>`
    + `${esc(t("chart.measured"))} ${text}</div>`;
}

function signedValue(v) {
  // "+1.2 kn": a signed error in the quantity's unit.
  return `${v > 0 ? "+" : ""}${valueText(v, currentVar())}`;
}

function utcText(time) {
  return `${new Date(time * 1000).toISOString().slice(5, 16).replace("T", " ")} UTC`;
}

function leadHover(h, x) {
  // The lead-time column under the pointer: every model's error there, best first.
  const i = Math.floor(((x - h.fr.left) / h.fr.w) * h.n);
  if (i < 0 || i >= h.n) return null;
  const rows = [];
  for (const id of h.models) for (const p of leadPoints(h.scores, id)) if (p.i === i) rows.push({ id, p });
  rows.sort(byMae);
  const b = h.scores.buckets[i];
  let html = tipHead(t("sci.tip.lead", { from: b.lead_from_h, to: b.lead_to_h }));
  for (const { id, p } of rows) {
    html += tipRow(id, `<strong>${withUnit(p.mae.toFixed(sciDecimals()), sciUnit())}</strong> `
      + `<span class="ci">± ${p.ci.toFixed(sciDecimals())} · n = ${p.n}</span>`);
  }
  return { html, cursorX: leadX(h.fr, h.n, i, 0), mark: null };
}

function byMae(a, b) {
  return a.p.mae - b.p.mae;
}

function scatterHover(h, x, y) {
  // The point under the pointer: that hour's measurement and every forecast for it.
  const pick = nearestPick(h.points, x, y);
  if (!pick) return null;
  let html = tipHead(utcText(pick.t)) + measuredRow(`<strong>${esc(valueText(pick.o, currentVar()))}</strong>`);
  for (const p of h.points) {
    if (p.t !== pick.t) continue;
    const value = esc(valueText(p.f, currentVar()));
    html += tipRow(p.id, `${p === pick ? `<strong>${value}</strong>` : value} `
      + `<span class="ci">${esc(t("sci.tip.error"))} ${esc(signedValue(p.f - p.o))}</span>`);
  }
  return { html, cursorX: null, mark: [pick.x, pick.y] };
}

function diurnalHover(h, x) {
  // The solar hour under the pointer: every model's mean error then.
  const hour = Math.floor(((x - h.fr.left) / h.fr.w) * HOURS_PER_DAY);
  if (hour < 0 || hour >= HOURS_PER_DAY) return null;
  const from = `${String(hour).padStart(2, "0")}:00`;
  const to = `${String((hour + 1) % HOURS_PER_DAY).padStart(2, "0")}:00`;
  let html = tipHead(t("sci.tip.hour", { from, to }));
  for (let k = 0; k < h.models.length; k++) {
    const v = h.means[k][hour];
    if (v !== null) html += tipRow(h.models[k], `<strong>${esc(signedValue(v))}</strong>`);
  }
  return { html, cursorX: h.fr.left + ((hour + 0.5) / HOURS_PER_DAY) * h.fr.w, mark: null };
}

function taylorHover(h, x, y) {
  // The model (or the measurement) under the pointer, with its three numbers.
  const pick = nearestPick(h.points, x, y);
  if (!pick) return null;
  if (pick.id === null) return { html: measuredRow(""), cursorX: null, mark: [pick.x, pick.y] };
  // Centred error relative to the measured spread: the distance to the measurement.
  const crmsd = Math.sqrt(Math.max(0, 1 + pick.ratio ** 2 - 2 * pick.ratio * pick.r));
  const html = tipRow(pick.id, `<span class="ci">n = ${pick.n}</span>`)
    + `<div>${esc(t("sci.taylorCorrAxis"))} <strong>${pick.r.toFixed(CORR_DECIMALS)}</strong></div>`
    + `<div>${esc(t("sci.taylorStdAxis"))} <strong>${pick.ratio.toFixed(2)}</strong></div>`
    + `<div>${esc(t("sci.tip.crmsd"))} <strong>${crmsd.toFixed(2)}</strong></div>`;
  return { html, cursorX: null, mark: [pick.x, pick.y] };
}

function sciHoverAt(x, y) {
  // What to show for the pointer at (x, y) on the analysis chart: {html,
  // cursorX (a column's line) or null, mark ([x, y] of a picked point) or null},
  // or null for nothing.
  const h = sciHover;
  if (!h || !inFrame(h.fr, x, y)) return null;
  if (h.tab === "lead") return leadHover(h, x);
  if (h.tab === "scatter") return scatterHover(h, x, y);
  if (h.tab === "diurnal") return diurnalHover(h, x);
  return taylorHover(h, x, y);
}

// --- Entry point ---------------------------------------------------------------------

function sciChartSvg(tab, series, scores, width, height) {
  // The analysis chart for a chart tab (app.js calls it in the scientific view).
  sciHover = null;
  if (!series) return "";
  if (tab === "lead") return leadChartSvg(scores, series, width, height);
  if (tab === "scatter") return scatterChartSvg(series, width, height);
  if (tab === "diurnal") return diurnalChartSvg(series, width, height);
  if (tab === "taylor") return taylorChartSvg(series, width, height);
  return "";
}
