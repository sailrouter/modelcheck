import { describe, expect, it } from "vitest";

import type { Series } from "../api/client";
import { ZOOM_MIN_SPAN_S } from "../config";
import { csvCell, scoreHeader } from "./csv";
import { niceAxis, niceStep, timeTickStep } from "./scale";
import { clampWindow, nearestPoint, valueAxis } from "./timeChart";
import { readUrlState, urlSearch } from "./urlState";

const H = 3600;
const SERIES: Series = {
  station: "X", var: "wind", since: 0, until: 100 * H, bucket: [0, 24],
  observations: [{ t: 0, wspd: 4 }, { t: H, wspd: 17 }, { t: 2 * H, wspd: 9 }],
  models: { a: [{ t: 0, wspd: 30 }] },
};

describe("axes", () => {
  it("picks round steps", () => {
    expect(niceStep(17)).toBe(5);
    expect(niceAxis(3, 17, true)).toEqual({ min: 0, max: 20, step: 5 });
    expect(timeTickStep(7 * 86400)).toBe(86400);
  });

  it("leaves hidden models out of the value axis", () => {
    const drawn = { hidden: new Set(["a"]), wind: true, direction: false, fromZero: true };
    expect(valueAxis(SERIES, { from: 0, to: 100 * H }, drawn).max).toBe(20);
    drawn.hidden.clear();
    expect(valueAxis(SERIES, { from: 0, to: 100 * H }, drawn).max).toBe(30);
  });
});

describe("zoom", () => {
  it("keeps the window inside the period and wide enough", () => {
    expect(clampWindow(SERIES, -10 * H, 5 * H)).toEqual({ from: 0, to: 15 * H });
    expect(clampWindow(SERIES, 50 * H, 50 * H)).toEqual({ from: 50 * H, to: 50 * H + ZOOM_MIN_SPAN_S });
    expect(clampWindow(SERIES, -H, 200 * H)).toBeNull();
  });

  it("finds the report nearest a time, within a limit", () => {
    expect(nearestPoint(SERIES.observations, H + 600, 1200)?.wspd).toBe(17);
    expect(nearestPoint(SERIES.observations, 50 * H, 1200)).toBeNull();
  });
});

describe("sharing", () => {
  it("round-trips the selection through the address", () => {
    const search = urlSearch({ station: "42058", variable: "wave_height", days: 7, bucket: 2, view: "sci" });
    expect(readUrlState(search)).toEqual({ station: "42058", variable: "wave_height", days: 7, bucket: 2, view: "sci" });
    expect(readUrlState("?days=abc").days).toBeNull();
  });

  it("quotes CSV cells only when needed", () => {
    expect(csvCell('say "hi", ok')).toBe('"say ""hi"", ok"');
    expect(csvCell(1.234567)).toBe("1.2346");
    expect(csvCell(null)).toBe("");
    expect(scoreHeader("m", false)).toContain("mae_ci95_m");
  });
});
