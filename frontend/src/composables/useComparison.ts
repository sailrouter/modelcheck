// The comparison's data for the selection: scores of every lead bucket,
// the chosen bucket's hours, where each model is read, and the station's
// description. installComparison() (once, in App) keeps them in step with
// the selection; components read them through useComparison().

import { computed, ref, shallowRef, watch } from "vue";

import {
  ApiError, type Cell, fetchDescription, fetchModelCells, fetchScores, fetchSeries, type Scores, type Series,
} from "../api/client";
import { useCatalogue } from "./useCatalogue";
import { useSelection } from "./useSelection";

const scores = shallowRef<Scores | null>(null);
const series = shallowRef<Series | null>(null);
// Why the data could not be loaded, or null.
const loadError = ref<string | null>(null);
const cells = shallowRef<{ station: string; cells: Record<string, Cell> }>({ station: "", cells: {} });
// The station whose description is being written right now, or "".
const describing = ref("");

function errorCode(err: unknown): string {
  return err instanceof ApiError ? err.code : String(err);
}

export function useComparison() {
  const selection = useSelection();
  const rows = computed(() => scores.value?.buckets[selection.bucket.value - 1]?.models ?? []);
  const modelCells = computed(() => (cells.value.station === selection.stationId.value ? cells.value.cells : {}));
  return { scores, series, loadError, rows, modelCells, describing };
}

async function loadScores(station: string, days: number, variable: string): Promise<void> {
  try {
    const body = await fetchScores(station, days, variable);
    const now = useSelection();
    if (now.stationId.value === station && now.variable.value === variable && now.days.value === days) {
      scores.value = body;
      loadError.value = null;
    }
  } catch (err) {
    loadError.value = errorCode(err);
  }
}

async function loadSeries(station: string, days: number, bucket: number, variable: string): Promise<void> {
  try {
    const body = await fetchSeries(station, days, bucket, variable);
    const now = useSelection();
    const same = now.stationId.value === station && now.variable.value === variable;
    if (same && now.days.value === days && now.bucket.value === bucket) series.value = body;
  } catch (err) {
    loadError.value = errorCode(err);
  }
}

async function loadCells(station: string): Promise<void> {
  // Fetched once per station on the server (one small request per model), then saved.
  try {
    const body = await fetchModelCells(station);
    cells.value = { station, cells: body.cells };
  } catch {
    // The tooltips show the fixed facts only.
  }
}

async function loadDescription(station: string, lang: string): Promise<void> {
  // Written once per station and language by SR.Intelligence and saved on the server.
  const selection = useSelection();
  describing.value = station;
  try {
    const body = await fetchDescription(station, lang);
    selection.setDescription(station, body.description);
  } catch {
    // No description then; the facts still stand.
  }
  if (describing.value === station) describing.value = "";
}

export function installComparison(lang: () => string): void {
  const selection = useSelection();
  const catalogue = useCatalogue();
  // The loaded station's id: a new description or a reload does not change it.
  const loaded = computed(() => selection.station.value?.id ?? "");
  // Scores: every lead bucket for the station, period and quantity.
  watch([loaded, selection.days, selection.variable, selection.detailRevision], ([id, days, variable]) => {
    if (id) void loadScores(id, days, variable);
  });
  // Series: the chosen lead bucket's hours.
  watch([loaded, selection.days, selection.bucket, selection.variable, selection.detailRevision],
    ([id, days, bucket, variable]) => {
      if (id) void loadSeries(id, days, bucket, variable);
    });
  watch(selection.stationId, (id) => {
    if (id) void loadCells(id);
  });
  watch(selection.station, (s) => {
    if (s && !s.description && catalogue.chatAvailable.value && describing.value !== s.id) void loadDescription(s.id, lang());
  });
}
