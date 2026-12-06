<script setup lang="ts">
// The station pane's first tab: the map, a big button that opens the local
// situation and asks SR.Intelligence for it, the description by
// SR.Intelligence, the note (curated, or built from kind and distance), and
// in the scientific view the method box. A drag handle sets the map's height (kept
// per browser); until then the map takes the room the text leaves.
import { computed, defineAsyncComponent, ref } from "vue";

import { MAP_HEIGHT_STORAGE_KEY, PANE_EXPLAIN, RATE_LIMITED, SPLIT_MIN_INFO_PX, SPLIT_MIN_MAP_PX } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useComparison } from "../composables/useComparison";
import { useExplain } from "../composables/useExplain";
import { usePane } from "../composables/usePane";
import { useSelection } from "../composables/useSelection";
import { useStoredNumber } from "../composables/useStoredNumber";
import { useText } from "../composables/useText";
import MethodBox from "./MethodBox.vue";
import PaneSplitter from "./PaneSplitter.vue";
import WheelSpinner from "./WheelSpinner.vue";

// The map library is most of the page's code: loaded as its own file, after the rest.
const StationMap = defineAsyncComponent(() => import("./StationMap.vue"));

const { t, tOr, locale } = useText();
const { station, stationId, openError, isSci } = useSelection();
const { describing } = useComparison();
const { chatAvailable } = useCatalogue();
const { paneTab } = usePane();
const explain = useExplain(() => locale.value);

function openExplanation(): void {
  // To the local situation; it is written now unless this selection already has one (or one is on its way).
  paneTab.value = PANE_EXPLAIN;
  void explain.ask();
}

const note = computed(() => {
  const s = station.value;
  if (openError.value === RATE_LIMITED) return t("station.rateLimited");
  if (openError.value) return t("station.openFailed", { error: openError.value });
  if (!s) return "";
  if (s.silent) return t("station.silent");
  const base = s.curated
    ? tOr(`note.station.${s.id}`, s.note)
    : tOr(`note.kind.${s.kind}`, s.note, { km: s.coast_km.toFixed(1), owner: s.operator || "NDBC" });
  return s.short_record ? `${base} ${t("station.shortRecord")}` : base;
});

// --- Map height --------------------------------------------------------------------
const tabEl = ref<HTMLElement | null>(null);
const boxEl = ref<HTMLElement | null>(null);
const mapHeight = useStoredNumber(MAP_HEIGHT_STORAGE_KEY);
const boxStyle = computed(() => (mapHeight.value === null ? {} : { flex: "none", height: `${mapHeight.value}px` }));

function resizeMap(delta: number): void {
  // The map grows by `delta`, at least SPLIT_MIN_MAP_PX, leaving the text SPLIT_MIN_INFO_PX.
  const room = (tabEl.value?.getBoundingClientRect().height ?? 0) - SPLIT_MIN_INFO_PX;
  const now = mapHeight.value ?? boxEl.value?.getBoundingClientRect().height ?? 0;
  mapHeight.value = Math.round(Math.max(SPLIT_MIN_MAP_PX, Math.min(now + delta, room)));
}
</script>

<template>
  <div ref="tabEl" class="station-tab" :class="{ sized: mapHeight !== null }">
    <!-- The large map is laid over the page (fixed), so this box's height only sets the small one. -->
    <div ref="boxEl" class="map-box" :style="boxStyle">
      <StationMap />
    </div>
    <PaneSplitter :aria-label="t('station.resizeMapAria')" :title="t('app.resizeTitle')" @resize="resizeMap" />
    <!-- Right under the map, outside the scrolling text, so it is always in sight. -->
    <button v-if="chatAvailable && station" type="button" class="btn-primary explain-button" @click="openExplanation">
      {{ explain.alreadyExplained.value ? t("explain.show") : t("explain.button") }}
    </button>
    <div class="info">
      <p v-if="station?.description" class="description">{{ station.description }}</p>
      <WheelSpinner v-else-if="describing === stationId" class="description" />
      <div class="note">{{ note }}</div>
      <MethodBox v-if="isSci" />
    </div>
  </div>
</template>

<style scoped>
/* The map takes the pane's height; the text below scrolls when short of room. */
.station-tab { flex: 1; display: flex; flex-direction: column; min-height: 0; }
.map-box { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }
.info { flex: 0 1 auto; min-height: 0; overflow-y: auto; }
/* Once the map has a height of its own, the text takes the rest of the tab. */
.sized .info { flex: 1 1 auto; }
.description { margin: 0 0 6px; line-height: 1.5; color: var(--theme-text-primary); }
.note { color: var(--theme-text-secondary); }
/* Big and full width: the way to SR.Intelligence's explanation should not be missed. */
.explain-button { flex: none; display: block; width: 100%; margin: 4px 0 10px; padding: 10px 16px; font-size: 15px;
  font-weight: 600; }
</style>
