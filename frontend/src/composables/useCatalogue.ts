// What the server tells the page once at start: every station, the tracked
// ones, the lead buckets, the quantities, the method's numbers.

import { computed, ref, shallowRef } from "vue";

import { fetchStations, type Method, type StationSummary, type VariableDef } from "../api/client";

const stations = shallowRef<StationSummary[]>([]);
// Ids collected continuously, most recently viewed first.
const tracked = ref<string[]>([]);
const regions = ref<string[]>([]);
const buckets = ref<number[][]>([]);
// Hours a model needs before it gets a score (server MIN_OBS_FOR_SCORE).
const minObs = ref(0);
const chatAvailable = ref(false);
const method = ref<Method | null>(null);
const variables = shallowRef<Map<string, VariableDef>>(new Map());

const stationsById = computed(() => {
  const out = new Map<string, StationSummary>();
  for (const s of stations.value) out.set(s.id, s);
  return out;
});

export function useCatalogue() {
  async function loadCatalogue(): Promise<void> {
    const body = await fetchStations();
    stations.value = body.stations;
    tracked.value = body.tracked;
    regions.value = body.regions;
    buckets.value = body.lead_buckets_h;
    minObs.value = body.min_obs;
    chatAvailable.value = body.chat_available;
    method.value = body.method;
    const byId = new Map<string, VariableDef>();
    for (const v of body.variables) byId.set(v.id, v);
    variables.value = byId;
  }

  function markViewed(id: string): void {
    // Most recently viewed first.
    tracked.value = [id, ...tracked.value.filter((other) => other !== id)];
  }

  function dropStation(id: string): void {
    // A station that sends no measurements leaves the map, the search and
    // the tracked list; the server stopped collecting it.
    tracked.value = tracked.value.filter((other) => other !== id);
    stations.value = stations.value.filter((s) => s.id !== id);
  }

  return {
    stations, stationsById, tracked, regions, buckets, minObs, chatAvailable, method, variables,
    loadCatalogue, markViewed, dropStation,
  };
}
