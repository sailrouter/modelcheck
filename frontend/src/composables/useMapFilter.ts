// Which kinds of station (airport, buoy …) and which data providers (METAR,
// NDBC, Copernicus) the map shows; everything is on until switched off. Kept
// per browser.

import { ref } from "vue";

import { MAP_HIDDEN_KINDS_KEY, MAP_HIDDEN_SOURCES_KEY } from "../config";

const hiddenKinds = ref<string[]>(readList(MAP_HIDDEN_KINDS_KEY));
const hiddenSources = ref<string[]>(readList(MAP_HIDDEN_SOURCES_KEY));

function readList(key: string): string[] {
  return (localStorage.getItem(key) ?? "").split(",").filter(Boolean);
}

function toggled(list: string[], item: string): string[] {
  return list.includes(item) ? list.filter((other) => other !== item) : [...list, item];
}

export function useMapFilter() {
  function toggleKind(kind: string): void {
    hiddenKinds.value = toggled(hiddenKinds.value, kind);
    localStorage.setItem(MAP_HIDDEN_KINDS_KEY, hiddenKinds.value.join(","));
  }

  function toggleSource(source: string): void {
    hiddenSources.value = toggled(hiddenSources.value, source);
    localStorage.setItem(MAP_HIDDEN_SOURCES_KEY, hiddenSources.value.join(","));
  }

  return { hiddenKinds, hiddenSources, toggleKind, toggleSource };
}
