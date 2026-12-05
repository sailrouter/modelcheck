// CSV export of the scores (every lead time) and of the chosen lead time's hours.

import type { Scores, ScoreRow, Series } from "../api/client";
import { CSV_DECIMALS, CSV_MIME, MS_PER_S } from "../config";
import { measuredByHour, pointValue } from "./science";

type Cell = string | number | null | undefined;

export function csvCell(value: Cell): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return String(Number(value.toFixed(CSV_DECIMALS)));
  return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

export function csvLine(cells: Cell[]): string {
  return cells.map(csvCell).join(",");
}

export function scoreHeader(unit: string, wind: boolean): string[] {
  const head = ["lead_from_h", "lead_to_h", "model", "rank", "status", "hours", `mae_${unit}`, `mae_ci95_${unit}`,
    `bias_${unit}`, `bias_ci95_${unit}`, `rmse_${unit}`, "r", "skill_vs_persistence"];
  return wind ? head.concat(["dir_mae_deg", "dir_bias_deg", "gust_mae_kn"]) : head;
}

function scoreLine(bucket: Scores["buckets"][number], row: ScoreRow, wind: boolean): string {
  const s = row.sci;
  const cells: Cell[] = [bucket.lead_from_h, bucket.lead_to_h, row.label, row.rank, row.status, row.n_obs,
    s?.mae, s?.mae_ci, s?.bias, s?.bias_ci, s?.rmse, s?.r, s?.skill];
  return csvLine(wind ? cells.concat([row.dir_mae_deg, row.dir_bias_deg, row.gust_mae_kn]) : cells);
}

export function scoreLines(scores: Scores, unit: string, wind: boolean): string[] {
  // Every lead time's scores, one line per model.
  const lines = [csvLine(scoreHeader(unit, wind))];
  for (const bucket of scores.buckets) for (const row of bucket.models) lines.push(scoreLine(bucket, row, wind));
  return lines;
}

function valuesByTime(series: Series, modelId: string, wind: boolean): Map<number, number | null> {
  const out = new Map<number, number | null>();
  for (const p of series.models[modelId] ?? []) out.set(p.t, pointValue(p, wind));
  return out;
}

export function dataLines(series: Series, labels: string[], wind: boolean): string[] {
  // One line per hour: the measured value and every model's forecast.
  const models = Object.keys(series.models);
  const measured = measuredByHour(series, wind);
  const byModel: Map<number, number | null>[] = [];
  for (const id of models) byModel.push(valuesByTime(series, id, wind));
  const hours = new Set(measured.keys());
  for (const m of byModel) for (const time of m.keys()) hours.add(time);
  const lines = [csvLine(["time_utc", "measured", ...labels])];
  for (const time of [...hours].sort(numberOrder)) {
    const cells: Cell[] = [new Date(time * MS_PER_S).toISOString(), measured.get(time)];
    for (const m of byModel) cells.push(m.get(time));
    lines.push(csvLine(cells));
  }
  return lines;
}

function numberOrder(a: number, b: number): number {
  return a - b;
}

export function download(name: string, lines: string[]): void {
  const url = URL.createObjectURL(new Blob([`${lines.join("\n")}\n`], { type: CSV_MIME }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}
