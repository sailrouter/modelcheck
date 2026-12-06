<script setup lang="ts">
// The page on a phone, answer first: the station, which model came closest,
// a big button for SR.Intelligence's explanation (opens in a sheet), the
// ranking, then the chart, map and description. The settings sit in a bar
// at the bottom and open in a sheet; "Change" opens the station choice.
import { computed, ref, watch } from "vue";

import { MOBILE_NOTE_STORAGE_KEY, MOBILE_SEPARATOR, VIEW_SCI } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useExplain } from "../composables/useExplain";
import { useMapView } from "../composables/useMapView";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";
import ChartCard from "./ChartCard.vue";
import ComparisonSettings from "./ComparisonSettings.vue";
import ExplainTab from "./ExplainTab.vue";
import MobileBest from "./MobileBest.vue";
import MobileRanking from "./MobileRanking.vue";
import MobileSheet from "./MobileSheet.vue";
import RecentStations from "./RecentStations.vue";
import StationPane from "./StationPane.vue";
import StationSearch from "./StationSearch.vue";

const { t, kindText, regionText, locale } = useText();
const selection = useSelection();
const { buckets, chatAvailable } = useCatalogue();
const { openFullMap } = useMapView();
const explain = useExplain(() => locale.value);
// The open sheet, or null.
const sheet = ref<"station" | "settings" | "explain" | null>(null);
const noteHidden = ref(localStorage.getItem(MOBILE_NOTE_STORAGE_KEY) === "1");

const facts = computed(() => {
  const s = selection.station.value;
  return s ? [kindText(s.kind), regionText(s.region)].join(MOBILE_SEPARATOR) : "";
});
const settingsSummary = computed(() => {
  const bucket = buckets.value[selection.bucket.value - 1];
  const parts = [t(`header.days${selection.days.value}`)];
  if (bucket) parts.push(`${bucket[0]}–${bucket[1]} h`);
  parts.push(t(selection.view.value === VIEW_SCI ? "view.sci" : "view.easy"));
  return parts.join(MOBILE_SEPARATOR);
});

// A station picked in the sheet closes it.
watch(selection.stationId, () => {
  if (sheet.value === "station") sheet.value = null;
});

function hideNote(): void {
  noteHidden.value = true;
  localStorage.setItem(MOBILE_NOTE_STORAGE_KEY, "1");
}

function openExplanation(): void {
  // The explanation in a sheet; it is written now unless this selection already has one (or one is on its way).
  sheet.value = "explain";
  void explain.ask();
}

function showAllStations(): void {
  sheet.value = null;
  openFullMap();
}
</script>

<template>
  <div class="mobile">
    <p v-if="!noteHidden" class="note">
      <span>{{ t("mobile.note") }}</span>
      <button type="button" class="ghost" :title="t('mobile.noteHide')" :aria-label="t('mobile.noteHide')" @click="hideNote">✕</button>
    </p>

    <section class="station-card">
      <div class="station-text">
        <strong>{{ selection.station.value?.name ?? "" }}</strong>
        <span class="muted">{{ facts }}</span>
      </div>
      <button type="button" class="btn-small change" @click="sheet = 'station'">{{ t("mobile.change") }} ›</button>
    </section>

    <MobileBest />
    <button v-if="chatAvailable && selection.station.value" type="button" class="btn-primary explain-button" @click="openExplanation">
      {{ explain.alreadyExplained.value ? t("explain.show") : t("explain.button") }}
    </button>
    <MobileRanking />
    <ChartCard />
    <StationPane />

    <div class="settings-bar">
      <span class="summary">{{ settingsSummary }}</span>
      <button type="button" class="btn-primary" @click="sheet = 'settings'">{{ t("mobile.settings") }}</button>
    </div>

    <MobileSheet v-if="sheet === 'station'" :title="t('sidebar.station')" @close="sheet = null">
      <template #top>
        <StationSearch />
        <button type="button" :title="t('map.expandTitle')" @click="showAllStations">{{ t("map.expand") }}</button>
      </template>
      <RecentStations />
    </MobileSheet>
    <MobileSheet v-if="sheet === 'settings'" :title="t('mobile.settings')" @close="sheet = null">
      <ComparisonSettings />
    </MobileSheet>
    <MobileSheet v-if="sheet === 'explain'" :title="t('explain.button')" @close="sheet = null">
      <ExplainTab />
    </MobileSheet>
  </div>
</template>

<style scoped>
/* One column as wide as the phone; nothing may push it wider (the page must not scroll sideways). */
.mobile { display: flex; flex-direction: column; gap: 12px; padding: 12px 12px 0; min-width: 0; }
.mobile > * { min-width: 0; }
.note { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 0; padding: 6px 6px 6px 12px;
  border-radius: 8px; background: var(--theme-bg-base); border: 1px solid var(--theme-border-subtle);
  color: var(--theme-text-secondary); font-size: 13px; }
.note button { padding: 2px 8px; }
.station-card { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 12px;
  border-radius: 10px; background: var(--theme-bg-base); border: 1px solid var(--theme-border-subtle); }
.station-text { display: flex; flex-direction: column; min-width: 0; }
.station-text strong { font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.station-text span { font-size: 12px; }
.change { flex: none; padding: 6px 10px; }
/* Big and full width, right under the answer: the way to SR.Intelligence's explanation. */
.explain-button { width: 100%; padding: 12px 16px; font-size: 15px; font-weight: 600; border-radius: 10px; }
/* Always at the bottom of the screen while the page scrolls under it. */
.settings-bar { position: sticky; bottom: 0; z-index: 10; margin: 0 -12px; padding: 10px 12px;
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  background: var(--theme-bg-overlay); border-top: 1px solid var(--theme-border-subtle); backdrop-filter: blur(6px); }
.summary { color: var(--theme-text-secondary); font-size: 13px; }
.settings-bar button { padding: 6px 14px; }
</style>
