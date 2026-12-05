// The analysis charts' numbers, from data the page already has: the
// scores of every lead bucket and the chosen bucket's hours.

import type { Scores, Series, SeriesPoint } from "../api/client";
import {
  DEG_PER_HOUR, DIURNAL_MIN_VALUES, HOUR_S, HOURS_PER_DAY, MS_PER_S, PAIR_TOLERANCE_S, STATUS_OK,
} from "../config";

/** A forecast hour with the measurement of the same hour. */
export interface Pair {
  t: number;
  f: number;
  o: number;
}

export function pointValue(p: SeriesPoint, wind: boolean): number | null {
  // Wind points carry speed and direction; every other quantity one value.
  const value = wind ? p.wspd : p.v;
  return value === undefined ? null : value;
}

export function measuredByHour(series: Series, wind: boolean): Map<number, number> {
  // Each full hour's measurement: the report nearest the hour, within the tolerance.
  const best = new Map<number, { value: number; off: number }>();
  for (const o of series.observations) {
    const value = pointValue(o, wind);
    if (value === null) continue;
    const hour = Math.round(o.t / HOUR_S) * HOUR_S;
    const off = Math.abs(o.t - hour);
    if (off > PAIR_TOLERANCE_S) continue;
    const seen = best.get(hour);
    if (!seen || off < seen.off) best.set(hour, { value, off });
  }
  const out = new Map<number, number>();
  for (const [hour, entry] of best) out.set(hour, entry.value);
  return out;
}

export function modelPairs(series: Series, modelId: string, measured: Map<number, number>, wind: boolean): Pair[] {
  // The model's forecast and the measurement of the same hour.
  const out: Pair[] = [];
  for (const p of series.models[modelId] ?? []) {
    const f = pointValue(p, wind);
    const o = measured.get(p.t);
    if (f !== null && o !== undefined) out.push({ t: p.t, f, o });
  }
  return out;
}

export function signedError(f: number, o: number, direction: boolean): number {
  // Forecast minus measured; for a direction the turn, + clockwise.
  return direction ? ((f - o + 540) % 360) - 180 : f - o;
}

export function meanOf(values: number[]): number {
  let sum = 0;
  for (const v of values) sum += v;
  return sum / values.length;
}

export function stdOf(values: number[]): number {
  const m = meanOf(values);
  let sum = 0;
  for (const v of values) sum += (v - m) * (v - m);
  return Math.sqrt(sum / values.length);
}

export function correlation(xs: number[], ys: number[]): number | null {
  const mx = meanOf(xs);
  const my = meanOf(ys);
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  for (let i = 0; i < xs.length; i++) {
    const dx = (xs[i] ?? mx) - mx;
    const dy = (ys[i] ?? my) - my;
    sxy += dx * dy;
    sxx += dx * dx;
    syy += dy * dy;
  }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
}

/** A model's error in one lead bucket, with its 95 % interval and hours. */
export interface LeadPoint {
  i: number;
  mae: number;
  ci: number;
  n: number;
}

export function leadPoints(scores: Scores, modelId: string): LeadPoint[] {
  // Every lead bucket where the model has a score.
  const out: LeadPoint[] = [];
  for (let i = 0; i < scores.buckets.length; i++) {
    for (const row of scores.buckets[i]?.models ?? []) {
      const mae = row.sci?.mae;
      if (row.model !== modelId || row.status !== STATUS_OK || mae === null || mae === undefined) continue;
      out.push({ i, mae, ci: row.sci?.mae_ci ?? 0, n: row.n_obs });
    }
  }
  return out;
}

export function solarHour(time: number, lon: number): number {
  // Local solar hour at the station (UTC shifted by longitude / 15°).
  const hour = new Date(time * MS_PER_S).getUTCHours() + lon / DEG_PER_HOUR;
  return ((Math.floor(hour) % HOURS_PER_DAY) + HOURS_PER_DAY) % HOURS_PER_DAY;
}

export function diurnalMeans(pairs: Pair[], lon: number, direction: boolean): (number | null)[] {
  // Mean signed error per solar hour of day (null where too few values).
  const buckets: number[][] = [];
  for (let h = 0; h < HOURS_PER_DAY; h++) buckets.push([]);
  for (const p of pairs) buckets[solarHour(p.t, lon)]?.push(signedError(p.f, p.o, direction));
  const out: (number | null)[] = [];
  for (const values of buckets) out.push(values.length >= DIURNAL_MIN_VALUES ? meanOf(values) : null);
  return out;
}

/** A model in the Taylor diagram: spread relative to the measurement, and correlation. */
export interface TaylorPoint {
  ratio: number;
  r: number;
  n: number;
}

export function taylorPoint(pairs: Pair[]): TaylorPoint | null {
  // Needs a couple of values per hour of day, and a measurement that varies.
  if (pairs.length < DIURNAL_MIN_VALUES * HOURS_PER_DAY) return null;
  const fs: number[] = [];
  const os: number[] = [];
  for (const p of pairs) {
    fs.push(p.f);
    os.push(p.o);
  }
  const so = stdOf(os);
  const r = correlation(fs, os);
  return so > 0 && r !== null ? { ratio: stdOf(fs) / so, r, n: pairs.length } : null;
}

export function centredError(point: TaylorPoint): number {
  // The distance to the measurement in the diagram: centred RMS error over the measured spread.
  return Math.sqrt(Math.max(0, 1 + point.ratio ** 2 - 2 * point.ratio * point.r));
}
