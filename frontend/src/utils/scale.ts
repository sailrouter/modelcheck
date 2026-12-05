// Axes: round steps for value axes and fitting steps for time axes.

import { MAX_TIME_TICKS, NICE_STEPS, TIME_TICK_STEPS_S, Y_TICKS_TARGET } from "../config";

export interface Axis {
  min: number;
  max: number;
  step: number;
}

export function niceStep(span: number): number {
  // The step of 1, 2 or 5 times a power of ten giving about Y_TICKS_TARGET lines.
  const raw = span > 0 ? span / Y_TICKS_TARGET : 1;
  const power = 10 ** Math.floor(Math.log10(raw));
  for (const m of NICE_STEPS) if (m * power >= raw) return m * power;
  return 10 * power;
}

export function stepDecimals(step: number): number {
  // Enough decimals to tell the axis labels apart (0.2 m needs one).
  return Math.max(0, -Math.floor(Math.log10(step)));
}

export function niceAxis(lo: number, hi: number, fromZero: boolean): Axis {
  // {min, max, step} covering [lo, hi] with about five round steps.
  const low = fromZero ? Math.min(0, lo) : lo;
  const step = niceStep(hi - low);
  const min = Math.floor(low / step) * step;
  return { min, max: Math.max(Math.ceil(hi / step) * step, min + step), step };
}

export function axisValues(axis: Axis): number[] {
  // Every line of the axis, min to max.
  const out: number[] = [];
  const n = Math.round((axis.max - axis.min) / axis.step);
  for (let i = 0; i <= n; i++) out.push(axis.min + i * axis.step);
  return out;
}

export function timeTickStep(span: number): number {
  for (const step of TIME_TICK_STEPS_S) if (span / step <= MAX_TIME_TICKS) return step;
  return TIME_TICK_STEPS_S[TIME_TICK_STEPS_S.length - 1] ?? span;
}

export function timeTicks(since: number, until: number, step: number): number[] {
  // Every full step between since and until.
  const out: number[] = [];
  for (let time = Math.ceil(since / step) * step; time <= until; time += step) out.push(time);
  return out;
}
