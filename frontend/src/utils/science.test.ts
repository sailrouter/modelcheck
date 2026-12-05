import { describe, expect, it } from "vitest";

import type { Scores, Series } from "../api/client";
import {
  centredError, correlation, diurnalMeans, leadPoints, measuredByHour, modelPairs, signedError, solarHour, taylorPoint,
} from "./science";

const H = 3600;
const T0 = 1795996800;  // a full hour

function series(): Series {
  return {
    station: "X", var: "wave_height", since: T0, until: T0 + 60 * H, bucket: [0, 24],
    // A report 5 min after each hour, and one 30 min off that never matches.
    observations: [{ t: T0 + 300, v: 1.0 }, { t: T0 + H + 300, v: 2.0 }, { t: T0 + 2 * H + 1800, v: 9 }],
    models: { a: [{ t: T0, v: 1.5 }, { t: T0 + H, v: 2.5 }, { t: T0 + 2 * H, v: 3 }] },
  };
}

describe("pairs", () => {
  it("matches each forecast hour with the report nearest that hour", () => {
    const measured = measuredByHour(series(), false);
    expect([...measured.entries()]).toEqual([[T0, 1.0], [T0 + H, 2.0]]);
    expect(modelPairs(series(), "a", measured, false)).toEqual([{ t: T0, f: 1.5, o: 1 }, { t: T0 + H, f: 2.5, o: 2 }]);
  });

  it("turns a direction error the short way round", () => {
    expect(signedError(350, 10, true)).toBe(-20);
    expect(signedError(10, 350, true)).toBe(20);
    expect(signedError(10, 8, false)).toBe(2);
  });
});

describe("statistics", () => {
  it("correlates perfectly related series", () => {
    expect(correlation([1, 2, 3], [2, 4, 6])).toBeCloseTo(1);
    expect(correlation([1, 1, 1], [1, 2, 3])).toBeNull();
  });

  it("places the solar hour by longitude", () => {
    const noonUtc = Date.UTC(2026, 11, 5, 12) / 1000;
    expect(solarHour(noonUtc, 15)).toBe(13);
    expect(solarHour(noonUtc, -180)).toBe(0);
  });

  it("averages the error per solar hour, needing two values", () => {
    const pairs = [{ t: T0, f: 3, o: 1 }, { t: T0 + 86400, f: 2, o: 1 }, { t: T0 + H, f: 5, o: 1 }];
    const means = diurnalMeans(pairs, 0, false);
    expect(means[solarHour(T0, 0)]).toBe(1.5);
    expect(means[solarHour(T0 + H, 0)]).toBeNull();
  });

  it("puts a perfect model on the measurement in the Taylor diagram", () => {
    const pairs = Array.from({ length: 60 }, (_, i) => ({ t: i * H, f: Math.sin(i), o: Math.sin(i) }));
    const p = taylorPoint(pairs);
    expect(p?.r).toBeCloseTo(1);
    expect(p?.ratio).toBeCloseTo(1);
    expect(p ? centredError(p) : 1).toBeCloseTo(0);
  });

  it("reads a model's error per lead bucket", () => {
    const row = { model: "a", label: "A", n_obs: 30, n_pairs: 30, status: "ok", sci: { mae: 1.2, mae_ci: 0.3, n_hours: 30 } };
    const scores: Scores = { station: "X", var: "wind", since: 0, until: 1,
      buckets: [{ lead_from_h: 0, lead_to_h: 24, models: [] }, { lead_from_h: 24, lead_to_h: 48, models: [row] }] };
    expect(leadPoints(scores, "a")).toEqual([{ i: 1, mae: 1.2, ci: 0.3, n: 30 }]);
  });
});
