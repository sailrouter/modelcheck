// What is being looked at: the station (and its details), the period, the
// lead bucket, the quantity, the view, the chart tab, hidden models, the
// list's sort and the chart's zoom.

import { computed, reactive, ref, shallowRef } from "vue";

import { ApiError, fetchStation, postTrack, type StationDetail } from "../api/client";
import {
  CHART_TAB_TIME, type ChartTab, DEFAULT_DAYS, KIND_DIRECTION, VAR_WIND, VIEW_EASY, VIEW_SCI, VIEW_STORAGE_KEY, type View,
} from "../config";
import type { Sort } from "../utils/ranking";
import { useCatalogue } from "./useCatalogue";

/** The zoomed time window (UNIX s). */
export interface Zoom {
  from: number;
  to: number;
}

const stationId = ref("");
const detail = shallowRef<StationDetail | null>(null);
// Why the station could not be opened, or null.
const openError = ref<string | null>(null);
const days = ref(DEFAULT_DAYS);
const bucket = ref(1);
const variable = ref(VAR_WIND);
const view = ref<View>(localStorage.getItem(VIEW_STORAGE_KEY) === VIEW_SCI ? VIEW_SCI : VIEW_EASY);
const chartTab = ref<ChartTab>(CHART_TAB_TIME);
const hidden = reactive(new Set<string>());
const sort = ref<Sort>({ key: null, desc: false });
const zoom = ref<Zoom | null>(null);
// Bumped when the station's details should be read again (after a collector run).
const detailRevision = ref(0);
// Bumped when opening a station started a load on the server (the progress
// polling asks at once instead of at its next idle turn).
export const loadingStarted = ref(0);

export function useSelection() {
  const catalogue = useCatalogue();

  // The selected station in full, or null while it loads.
  const station = computed(() => (detail.value && detail.value.id === stationId.value ? detail.value : null));
  const currentVar = computed(() => catalogue.variables.value.get(variable.value)
    ?? catalogue.variables.value.get(VAR_WIND) ?? null);
  const isWind = computed(() => variable.value === VAR_WIND);
  const isSci = computed(() => view.value === VIEW_SCI);
  const isDirection = computed(() => currentVar.value?.kind === KIND_DIRECTION);
  const unit = computed(() => (isWind.value ? "kn" : (currentVar.value?.unit ?? "")));

  async function selectStation(id: string, lang: string): Promise<void> {
    // Mark it viewed (a new one is tracked and its last week loaded on the
    // server), then load its details; the data follow (useComparison).
    if (id === stationId.value && station.value) return;
    stationId.value = id;
    hidden.clear();
    zoom.value = null;
    openError.value = null;
    try {
      const [track, body] = await Promise.all([postTrack(id), fetchStation(id, lang)]);
      if (stationId.value !== id) return;
      if (!track.silent) catalogue.markViewed(id);
      detail.value = body;
      if (body.silent) catalogue.dropStation(id);
      if (!body.variables.includes(variable.value)) variable.value = body.variables[0] ?? VAR_WIND;
      if (track.loading) loadingStarted.value += 1;
    } catch (err) {
      openError.value = err instanceof ApiError ? err.code : String(err);
    }
  }

  async function reloadStation(lang: string): Promise<void> {
    // After a collector run or a language switch: height, record length and
    // the description in the page language may have changed.
    const id = stationId.value;
    if (!id) return;
    try {
      const body = await fetchStation(id, lang);
      if (stationId.value === id) detail.value = body;
    } catch {
      // Keep the details we have.
    }
    detailRevision.value += 1;
  }

  function setView(next: View): void {
    view.value = next;
    localStorage.setItem(VIEW_STORAGE_KEY, next);
  }

  function setDescription(id: string, description: string): void {
    if (detail.value && detail.value.id === id) detail.value = { ...detail.value, description };
  }

  return {
    stationId, station, openError, days, bucket, variable, view, chartTab, hidden, sort, zoom, detailRevision,
    currentVar, isWind, isSci, isDirection, unit, selectStation, reloadStation, setView, setDescription,
  };
}
