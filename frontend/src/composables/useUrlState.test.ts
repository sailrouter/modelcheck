// @vitest-environment happy-dom
import { beforeEach, expect, it } from "vitest";

import type { StationSummary } from "../api/client";
import { DEFAULT_STATION, STATION_STORAGE_KEY } from "../config";
import { useCatalogue } from "./useCatalogue";
import { takeUrlState } from "./useUrlState";

function summary(id: string): StationSummary {
  return { id, name: id, lat: 0, lon: 0, kind: "airport", region: "", source: "metar" };
}

beforeEach(() => {
  localStorage.clear();
  history.replaceState(null, "", "/");
  const catalogue = useCatalogue();
  catalogue.stations.value = [summary("LDRI"), summary("LDSP"), summary(DEFAULT_STATION)];
  catalogue.tracked.value = ["LDSP", DEFAULT_STATION];
});

it("opens the default station for a new visitor, whatever others viewed last", () => {
  expect(takeUrlState()).toBe(DEFAULT_STATION);
});

it("opens the station a returning visitor had last", () => {
  localStorage.setItem(STATION_STORAGE_KEY, "LDRI");
  expect(takeUrlState()).toBe("LDRI");
});

it("opens a link's station before the remembered one", () => {
  localStorage.setItem(STATION_STORAGE_KEY, "LDSP");
  history.replaceState(null, "", "/?station=LDRI");
  expect(takeUrlState()).toBe("LDRI");
});

it("opens the default station when the remembered one is gone", () => {
  localStorage.setItem(STATION_STORAGE_KEY, "GONE");
  expect(takeUrlState()).toBe(DEFAULT_STATION);
});

it("opens the station anyone viewed last while the default is silent", () => {
  useCatalogue().dropStation(DEFAULT_STATION);
  expect(takeUrlState()).toBe("LDSP");
});
