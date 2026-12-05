// What one cell of the ranking list shows: the number with its unit, the
// 95 % interval (scientific view) and the direction's turn arrow.

import type { ScoreRow, VariableDef } from "../api/client";
import { CORR_DECIMALS } from "../config";
import { fmt, isMissing, sciDecimals, signed, skillText, valueText, withUnit } from "./format";

export interface CellContent {
  text: string;
  // "± 0.57", or null.
  ci: string | null;
  // The mean turn in degrees for the ↻ / ↺ mark, or null.
  turn: number | null;
}

export interface CellContext {
  wind: boolean;
  direction: boolean;
  v: VariableDef;
  // The unit of the scores: knots for the wind, the quantity's own otherwise.
  unit: string;
}

function plain(text: string, turn: number | null = null): CellContent {
  return { text, ci: null, turn };
}

function withCi(value: number | null | undefined, ci: number | null | undefined, isSigned: boolean,
  ctx: CellContext): CellContent {
  // "3.11 kn" with "± 0.57".
  if (isMissing(value)) return plain("–");
  const d = sciDecimals(ctx.v);
  const text = withUnit(isSigned ? signed(value.toFixed(d), value) : value.toFixed(d), ctx.unit);
  return { text, ci: isMissing(ci) ? null : `± ${ci.toFixed(d)}`, turn: null };
}

function sciCell(row: ScoreRow, key: string, ctx: CellContext): CellContent | null {
  const s = row.sci;
  if (key === "sci.mae") return { ...withCi(s?.mae, s?.mae_ci, false, ctx), turn: ctx.direction ? s?.bias ?? null : null };
  if (key === "sci.bias") return withCi(s?.bias, s?.bias_ci, true, ctx);
  if (key === "sci.rmse") return plain(isMissing(s?.rmse) ? "–" : withUnit(s.rmse.toFixed(sciDecimals(ctx.v)), ctx.unit));
  if (key === "sci.r") return plain(isMissing(s?.r) ? "–" : s.r.toFixed(CORR_DECIMALS));
  if (key === "sci.skill") return plain(skillText(s?.skill));
  return null;
}

function windCell(row: ScoreRow, key: string): CellContent | null {
  if (key === "mae_kn") return plain(fmt(row.mae_kn, "kn"));
  if (key === "bias_kn") return plain(isMissing(row.bias_kn) ? "–" : signed(fmt(row.bias_kn, "kn"), row.bias_kn));
  if (key === "dir_mae_deg") return plain(fmt(row.dir_mae_deg, "°"), row.dir_bias_deg ?? null);
  if (key === "gust_mae_kn") return plain(fmt(row.gust_mae_kn, "kn"));
  return null;
}

function valueCell(row: ScoreRow, key: string, ctx: CellContext): CellContent {
  if (key === "bias") return plain(isMissing(row.bias) ? "–" : signed(valueText(row.bias, ctx.v), row.bias));
  return plain(valueText(row.mae, ctx.v), ctx.direction ? row.bias ?? null : null);
}

export function cellContent(row: ScoreRow, key: string, ctx: CellContext): CellContent {
  return sciCell(row, key, ctx) ?? windCell(row, key) ?? valueCell(row, key, ctx);
}
