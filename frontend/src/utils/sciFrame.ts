// The analysis charts' plot area and the pixel position of a value in it.

import { HOVER_PICK_PX, SCI_MARGIN } from "../config";
import { type Axis, axisValues, stepDecimals } from "./scale";

export interface Frame {
  width: number;
  height: number;
  left: number;
  top: number;
  w: number;
  h: number;
}

export interface Tick {
  at: number;
  label: string;
}

export function frame(width: number, height: number): Frame {
  return {
    width, height, left: SCI_MARGIN.left, top: SCI_MARGIN.top,
    w: Math.max(1, width - SCI_MARGIN.left - SCI_MARGIN.right),
    h: Math.max(1, height - SCI_MARGIN.top - SCI_MARGIN.bottom),
  };
}

export function square(fr: Frame): Frame {
  // The largest square in the plot, centred: same scale on both axes.
  const side = Math.min(fr.w, fr.h);
  return { ...fr, left: fr.left + (fr.w - side) / 2, w: side, h: side };
}

export function px(fr: Frame, axis: Axis, value: number, vertical: boolean): number {
  // A value's pixel position on the plot's horizontal or vertical axis.
  const share = (value - axis.min) / (axis.max - axis.min);
  return vertical ? fr.top + fr.h - share * fr.h : fr.left + share * fr.w;
}

export function ticks(fr: Frame, axis: Axis, vertical: boolean): Tick[] {
  const decimals = stepDecimals(axis.step);
  const out: Tick[] = [];
  for (const v of axisValues(axis)) out.push({ at: px(fr, axis, v, vertical), label: v.toFixed(decimals) });
  return out;
}

export function inFrame(fr: Frame, x: number, y: number): boolean {
  return x >= fr.left && x <= fr.left + fr.w && y >= fr.top && y <= fr.top + fr.h;
}

export function nearestPick<T extends { x: number; y: number }>(points: T[], x: number, y: number): T | null {
  // The drawn point closest to the pointer, if within HOVER_PICK_PX.
  let best: T | null = null;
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

export function column(fr: Frame, x: number, n: number): number | null {
  // Which of n equal columns of the plot x lies in, or null outside.
  const i = Math.floor(((x - fr.left) / fr.w) * n);
  return i >= 0 && i < n ? i : null;
}
