import { describe, expect, it } from "vitest";

import type { StationSummary } from "../api/client";
import { stationFeatures, stationsFilter } from "./mapData";

const BUOY: StationSummary = { id: "6100218", name: "Ancona", lat: 43.8, lon: 13.7, kind: "moored", region: "Adriatic",
  source: "copernicus" };

describe("map data", () => {
  it("gives every station its kind and provider", () => {
    const props = stationFeatures([BUOY], new Set()).features[0]?.properties;
    expect(props).toMatchObject({ kind: "moored", source: "copernicus", tracked: false });
  });

  it("hides the kinds and providers switched off", () => {
    expect(stationsFilter(["airport"], ["ndbc"])).toEqual(["all",
      ["!", ["in", ["get", "kind"], ["literal", ["airport"]]]],
      ["!", ["in", ["get", "source"], ["literal", ["ndbc"]]]]]);
  });
});
