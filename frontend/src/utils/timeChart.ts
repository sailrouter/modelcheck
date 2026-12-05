// The time-series chart's geometry: the visible window, its scales, and
// where each point lands.

import type { Series, SeriesPoint } from "../api/client";
import { DIRECTION_MAX_DEG, DIRECTION_STEP_DEG, MARGIN, ZOOM_MIN_SPAN_S } from "../config";
import { type Axis, niceStep } from "./scale";
import { pointValue } from "./science";

export interface Window {
  from: number;
  to: number;
}

export interface Scales {
  width: number;
  height: number;
  y: Axis;
  since: number;
  until: number;
  span: number;
  w: number;
  h: number;
}

export interface Drawn {
  hidden: Set<string>;
  wind: boolean;
  direction: boolean;
  fromZero: boolean;
}

export function viewRange(series: Series, zoom: Window | null): Window {
  // The visible window: the zoom if one is set, else the whole period.
  return zoom ?? { from: series.since, to: series.until };
}

export function visibleExtent(series: Series, view: Window, drawn: Drawn): [number, number] | null {
  // [lowest, highest] value drawn in the window (shown models only), or null.
  let lo = Infinity;
  let hi = -Infinity;
  const lists: SeriesPoint[][] = [series.observations];
  for (const [id, points] of Object.entries(series.models)) if (!drawn.hidden.has(id)) lists.push(points);
  for (const points of lists) {
    for (const p of points) {
      const value = pointValue(p, drawn.wind);
      if (value === null || p.t < view.from || p.t > view.to) continue;
      lo = Math.min(lo, value);
      hi = Math.max(hi, value);
    }
  }
  return lo <= hi ? [lo, hi] : null;
}

export function valueAxis(series: Series, view: Window, drawn: Drawn): Axis {
  // A direction runs 0-360°; anything else gets round steps round what is drawn.
  if (drawn.direction) return { min: 0, max: DIRECTION_MAX_DEG, step: DIRECTION_STEP_DEG };
  const [low, high] = visibleExtent(series, view, drawn) ?? [0, 1];
  const lo = drawn.fromZero ? 0 : low;
  const step = niceStep(high - lo);
  const min = Math.floor(lo / step) * step;
  return { min, max: Math.max(Math.ceil(high / step) * step, min + step), step };
}

export function scales(series: Series, zoom: Window | null, drawn: Drawn, width: number, height: number): Scales {
  const view = viewRange(series, zoom);
  return {
    width, height, y: valueAxis(series, view, drawn), since: view.from, until: view.to,
    span: Math.max(1, view.to - view.from),
    w: Math.max(1, width - MARGIN.left - MARGIN.right),
    h: Math.max(1, height - MARGIN.top - MARGIN.bottom),
  };
}

export function xOf(sc: Scales, time: number): number {
  return MARGIN.left + ((time - sc.since) / sc.span) * sc.w;
}

export function timeAt(sc: Scales, x: number): number {
  return sc.since + ((x - MARGIN.left) / sc.w) * sc.span;
}

export function yOf(sc: Scales, value: number): number {
  return MARGIN.top + sc.h - ((value - sc.y.min) / (sc.y.max - sc.y.min)) * sc.h;
}

export function inPlot(sc: Scales, x: number): boolean {
  return x >= MARGIN.left && x <= MARGIN.left + sc.w;
}

export function linePoints(points: SeriesPoint[], sc: Scales, wind: boolean): [number, number][] {
  // Every point with a value, in pixels.
  const out: [number, number][] = [];
  for (const p of points) {
    const value = pointValue(p, wind);
    if (value !== null) out.push([xOf(sc, p.t), yOf(sc, value)]);
  }
  return out;
}

export function polyline(points: [number, number][]): string {
  return points.map(pairText).join(" ");
}

function pairText(p: [number, number]): string {
  return `${p[0].toFixed(1)},${p[1].toFixed(1)}`;
}

export function clampWindow(series: Series, from: number, to: number): Window | null {
  // [from, to] kept inside the whole period; the whole period itself (or
  // wider) means no zoom at all.
  const full = series.until - series.since;
  const span = Math.min(Math.max(to - from, ZOOM_MIN_SPAN_S), full);
  if (span >= full) return null;
  const start = Math.min(Math.max(from, series.since), series.until - span);
  return { from: start, to: start + span };
}

export function nearestPoint(points: SeriesPoint[], time: number, within: number): SeriesPoint | null {
  // Binary search in the time-sorted points; null when none is close.
  let lo = 0;
  let hi = points.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((points[mid]?.t ?? 0) < time) lo = mid + 1;
    else hi = mid;
  }
  let best: SeriesPoint | null = null;
  for (const p of [points[lo - 1], points[lo]]) {
    if (p && (!best || Math.abs(p.t - time) < Math.abs(best.t - time))) best = p;
  }
  return best && Math.abs(best.t - time) <= within ? best : null;
}
