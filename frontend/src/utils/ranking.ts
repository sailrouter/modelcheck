// The ranking list: which columns a quantity and view have, and sorting.

import type { ScoreRow } from "../api/client";
import {
  COL_HOURS, COL_HOURS_SCI, COL_MODEL, type Column, HEAD_DIRECTION, HEAD_SCALAR, HEAD_SCI,
  HEAD_SCI_DIRECTION, HEAD_SCI_WIND_EXTRA, HEAD_WIND, STATUS_OK,
} from "../config";

export interface Sort {
  // A column key, or null for the server's ranking (best error first).
  key: string | null;
  desc: boolean;
}

export function headColumns(sci: boolean, wind: boolean, direction: boolean): Column[] {
  // The value columns between the model and the hours.
  if (sci) {
    if (wind) return HEAD_SCI.concat(HEAD_SCI_WIND_EXTRA);
    return direction ? HEAD_SCI_DIRECTION : HEAD_SCI;
  }
  if (wind) return HEAD_WIND;
  return direction ? HEAD_DIRECTION : HEAD_SCALAR;
}

export function hoursColumn(sci: boolean): Column {
  return sci ? COL_HOURS_SCI : COL_HOURS;
}

export function columnByKey(columns: Column[], key: string | null): Column | null {
  if (key === null) return null;
  for (const col of columns) if (col.key === key) return col;
  return null;
}

export function fieldValue(row: ScoreRow, key: string): number | string | null {
  // A row's value for a column key; "sci.mae" reaches into the row's sci numbers.
  let value: unknown = row;
  for (const part of key.split(".")) {
    value = value !== null && typeof value === "object" ? (value as Record<string, unknown>)[part] : undefined;
  }
  return typeof value === "number" || typeof value === "string" ? value : null;
}

function sortValue(row: ScoreRow, col: Column): number | string | null {
  // The value a row sorts by, or null (no score yet: always last).
  const value = fieldValue(row, col.key);
  if (value === null) return null;
  return col.abs && typeof value === "number" ? Math.abs(value) : value;
}

export function compareRows(a: ScoreRow, b: ScoreRow, col: Column, desc: boolean, lang: string): number {
  const va = sortValue(a, col);
  const vb = sortValue(b, col);
  if (va === null || vb === null) return Number(va === null) - Number(vb === null);
  const d = typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb), lang);
  return desc ? -d : d;
}

export function nextSort(current: Sort, col: Column): Sort {
  // First click sorts the column (best first), the next reverses it.
  if (current.key === col.key) return { key: col.key, desc: !current.desc };
  return { key: col.key, desc: Boolean(col.desc) };
}

export function positions(rows: ScoreRow[]): Map<string, number> {
  // The easy view's rank: the position in the server's order (scored rows only).
  const out = new Map<string, number>();
  for (const row of rows) if (row.status === STATUS_OK) out.set(row.model, out.size + 1);
  return out;
}

export function inOrder(ids: string[], order: string[]): string[] {
  // The ids in the list's order (`order`); ids the list lacks follow, as they came.
  const place = new Map(order.map((id, i) => [id, i]));
  return [...ids].sort((a, b) => placeIn(place, a) - placeIn(place, b));
}

function placeIn(place: Map<string, number>, id: string): number {
  // An id's position in the list, or after every listed one.
  return place.get(id) ?? place.size;
}

export function allColumns(columns: Column[], sci: boolean): Column[] {
  // Model, value columns and hours: every sortable column.
  return [COL_MODEL, ...columns, hoursColumn(sci)];
}
