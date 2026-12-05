import { describe, expect, it } from "vitest";

import type { ScoreRow, VariableDef } from "../api/client";
import { HEAD_SCI, HEAD_WIND } from "../config";
import { cellContent } from "./cells";
import { columnByKey, compareRows, fieldValue, headColumns, inOrder, nextSort, positions } from "./ranking";
import { richBlocks } from "./richText";

function row(model: string, mae: number | null, bias = 0): ScoreRow {
  // A row with too few hours (mae null) carries no numbers, as from the server.
  if (mae === null) return { model, label: model.toUpperCase(), n_obs: 3, n_pairs: 3, status: "not_enough_data" };
  return { model, label: model.toUpperCase(), n_obs: 30, n_pairs: 30, status: "ok",
    mae_kn: mae, bias_kn: bias, sci: { mae, mae_ci: 0.4, bias, bias_ci: 0.2, rmse: 1, r: 0.8, skill: 0.25, n_hours: 30 } };
}

const WIND: VariableDef = { id: "wind", label: "Wind", unit: "kn", kind: "scalar", decimals: 0, from_zero: true };
const DIR: VariableDef = { id: "wave_direction", label: "Dir", unit: "°", kind: "direction", decimals: 0, from_zero: true };

describe("ranking", () => {
  it("picks the columns of view and quantity", () => {
    expect(headColumns(false, true, false)).toBe(HEAD_WIND);
    expect(headColumns(true, false, false)).toBe(HEAD_SCI);
    expect(headColumns(true, true, false).length).toBe(HEAD_SCI.length + 2);
  });

  it("puts models in the list's order, unknown ones last", () => {
    expect(inOrder(["c", "x", "a", "b"], ["b", "a", "c"])).toEqual(["b", "a", "c", "x"]);
  });

  it("reads nested scientific numbers", () => {
    expect(fieldValue(row("a", 2), "sci.mae")).toBe(2);
    expect(fieldValue(row("a", 2), "sci.nothing")).toBeNull();
  });

  it("sorts a bias by size, unscored rows last", () => {
    const col = columnByKey(HEAD_WIND, "bias_kn");
    if (!col) throw new Error("no column");
    const rows = [row("a", 1, -3), row("b", null), row("c", 1, 1)];
    const sorted = [...rows].sort((x, y) => compareRows(x, y, col, false, "en"));
    expect(sorted.map((r) => r.model)).toEqual(["c", "a", "b"]);
  });

  it("reverses on the second click and ranks scored rows only", () => {
    const col = HEAD_WIND[0];
    if (!col) throw new Error("no column");
    expect(nextSort({ key: col.key, desc: false }, col)).toEqual({ key: col.key, desc: true });
    expect([...positions([row("a", 1), row("b", null), row("c", 2)])]).toEqual([["a", 1], ["c", 2]]);
  });
});

describe("cells", () => {
  it("writes a value with its interval and a direction with its turn", () => {
    const ctx = { wind: true, direction: false, v: WIND, unit: "kn" };
    expect(cellContent(row("a", 3.114), "sci.mae", ctx)).toEqual({ text: "3.1 kn", ci: "± 0.4", turn: null });
    expect(cellContent(row("a", 3, 2), "bias_kn", ctx).text).toBe("+2.0 kn");
    expect(cellContent(row("a", 3), "sci.skill", ctx).text).toBe("+25 %");
    const dir = { wind: false, direction: true, v: DIR, unit: "°" };
    expect(cellContent({ ...row("a", 1), mae: 20, bias: -12 }, "mae", dir)).toEqual({ text: "20°", ci: null, turn: -12 });
  });
});

describe("rich text", () => {
  it("splits paragraphs, lists and bold parts", () => {
    const blocks = richBlocks("**Bora** blows.\n\n- jets\n- wakes");
    expect(blocks[0]).toEqual({ list: false, lines: [[{ text: "Bora", bold: true }, { text: " blows.", bold: false }]] });
    expect(blocks[1]?.list).toBe(true);
    expect(blocks[1]?.lines).toEqual([[{ text: "jets", bold: false }], [{ text: "wakes", bold: false }]]);
  });

  it("never turns text into markup", () => {
    expect(richBlocks("<b>x</b>")[0]?.lines[0]?.[0]?.text).toBe("<b>x</b>");
  });
});
