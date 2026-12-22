// @vitest-environment happy-dom
import { beforeEach, expect, it } from "vitest";

import type { StationSummary } from "../api/client";
import { DEFAULT_STATION } from "../config";
import { useCatalogue } from "./useCatalogue";
import { takeUrlState } from "./useUrlState";

function summary(id: string): StationSummary {
  return { id, name: id, lat: 0, lon: 0, kind: "airport", region: "", source: "metar" };
}

beforeEach(() => {
  history.replaceState(null, "", "/");
  const catalogue = useCatalogue();
  catalogue.stations.value = [summary("LDRI"), summary("LDSP"), summary(DEFAULT_STATION)];
  catalogue.tracked.value = ["LDSP", DEFAULT_STATION];
});

it("opens the default station without a link, whatever others viewed last", () => {
  expect(takeUrlState()).toBe(DEFAULT_STATION);
});

it("opens a link's station", () => {
  history.replaceState(null, "", "/?station=LDRI");
  expect(takeUrlState()).toBe("LDRI");
});

it("opens the most recently viewed station while the default is silent", () => {
  useCatalogue().dropStation(DEFAULT_STATION);
  expect(takeUrlState()).toBe("LDSP");
});
