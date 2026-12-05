<script setup lang="ts">
// The page: top bar, the station's headline, the left pane (map, station,
// local situation) and the right pane (ranking list, chart), each pair
// resizable, plus the download progress card.
import { computed, onMounted, ref, watch } from "vue";

import AboutPage from "./components/AboutPage.vue";
import AppHeader from "./components/AppHeader.vue";
import ChartCard from "./components/ChartCard.vue";
import ExplainCard from "./components/ExplainCard.vue";
import PaneSplitter from "./components/PaneSplitter.vue";
import ProgressOverlay from "./components/ProgressOverlay.vue";
import RankingCard from "./components/RankingCard.vue";
import SidePanel from "./components/SidePanel.vue";
import StationCard from "./components/StationCard.vue";
import StationHead from "./components/StationHead.vue";
import {
  COL_DEFAULT_LEFT_PX, COL_MAX_LEFT_PX, COL_MIN_LEFT_PX, COL_MIN_RIGHT_PX, COL_STORAGE_KEY, COPYRIGHT_YEAR, PAGE_ABOUT,
  PAGE_MAIN, PRODUCT, SPLIT_MIN_CHART_PX, SPLIT_MIN_EXPLAIN_PX, SPLIT_MIN_LIST_PX, SPLIT_MIN_STATION_PX,
  SPLIT_STORAGE_KEY, STATION_SPLIT_STORAGE_KEY,
} from "./config";
import { usePage } from "./composables/usePage";
import { useCatalogue } from "./composables/useCatalogue";
import { installComparison } from "./composables/useComparison";
import { installExplain } from "./composables/useExplain";
import { useSelection } from "./composables/useSelection";
import { installStatus } from "./composables/useStatus";
import { useStoredNumber } from "./composables/useStoredNumber";
import { useText } from "./composables/useText";
import { installUrlSync, takeUrlState } from "./composables/useUrlState";
import { chooseLanguage, setLanguage } from "./i18n";

const { t, locale } = useText();
const catalogue = useCatalogue();
const selection = useSelection();
const { isAbout, go } = usePage();
const BASE_URL = import.meta.env.BASE_URL;
const ready = ref(false);
const startError = ref<string | null>(null);

// Picking another station (search, tracked list) from the about page goes back to the comparison.
watch(selection.stationId, (id, before) => {
  if (before && id !== before && isAbout.value) go(PAGE_MAIN);
});

function lang(): string {
  return locale.value;
}

function reload(): void {
  void selection.reloadStation(lang());
}

installComparison(lang);
installExplain();
installUrlSync();

onMounted(async () => {
  try {
    await setLanguage(chooseLanguage());
    await catalogue.loadCatalogue();
  } catch (err) {
    startError.value = String(err);
    return;
  }
  ready.value = true;
  installStatus(reload);
  void selection.selectStation(takeUrlState(), lang());
});

// Another language: the station's description in it.
watch(locale, reload);
watch(locale, () => { document.title = `${t("app.title")} · SailRouter`; }, { immediate: true });

// --- Resizable panes ---------------------------------------------------------------
const main = ref<HTMLElement | null>(null);
const leftCol = ref<HTMLElement | null>(null);
const rightCol = ref<HTMLElement | null>(null);
const leftWidth = useStoredNumber(COL_STORAGE_KEY);
const listHeight = useStoredNumber(SPLIT_STORAGE_KEY);
const stationHeight = useStoredNumber(STATION_SPLIT_STORAGE_KEY);
const mainStyle = computed(() => ({ "--left-w": `${leftWidth.value ?? COL_DEFAULT_LEFT_PX}px` }));
const listStyle = computed(() => fixedHeight(listHeight.value));
const stationStyle = computed(() => fixedHeight(stationHeight.value));

function fixedHeight(px: number | null): Record<string, string> {
  // A pane the user has sized keeps that height; before that it takes its natural one.
  return px === null ? {} : { flex: "none", height: `${px}px` };
}

function paneHeight(col: HTMLElement | null, pane: string, current: number | null, delta: number,
  min: number, minRest: number): number {
  // The upper pane's new height: grown by `delta`, at least `min`, leaving the lower one `minRest`.
  const room = (col?.getBoundingClientRect().height ?? 0) - minRest;
  const now = current ?? col?.querySelector<HTMLElement>(pane)?.getBoundingClientRect().height ?? 0;
  return Math.round(Math.max(min, Math.min(now + delta, room)));
}

function resizeLeft(delta: number): void {
  const room = (main.value?.getBoundingClientRect().width ?? 0) - COL_MIN_RIGHT_PX;
  const next = (leftWidth.value ?? COL_DEFAULT_LEFT_PX) + delta;
  leftWidth.value = Math.round(Math.max(COL_MIN_LEFT_PX, Math.min(next, COL_MAX_LEFT_PX, room)));
}

function resizeList(delta: number): void {
  listHeight.value = paneHeight(rightCol.value, ".ranking-card", listHeight.value, delta, SPLIT_MIN_LIST_PX,
    SPLIT_MIN_CHART_PX);
}

function resizeStation(delta: number): void {
  stationHeight.value = paneHeight(leftCol.value, ".station-card", stationHeight.value, delta, SPLIT_MIN_STATION_PX,
    SPLIT_MIN_EXPLAIN_PX);
}
</script>

<template>
  <div class="page">
    <AppHeader v-if="ready" />
    <div v-if="ready" class="body">
      <!-- The comparison stays loaded (map, charts) while the about page is open. -->
      <SidePanel v-show="!isAbout" />
      <div v-show="!isAbout" class="content">
        <StationHead />
        <main ref="main" :style="mainStyle">
          <div ref="leftCol" class="col left-col">
            <StationCard :style="stationStyle" />
            <PaneSplitter :aria-label="t('app.resizeStationAria')" :title="t('app.resizeTitle')" @resize="resizeStation" />
            <ExplainCard />
          </div>
          <PaneSplitter vertical :aria-label="t('app.resizeLeftAria')" :title="t('app.resizeTitle')" @resize="resizeLeft" />
          <div ref="rightCol" class="col right-col">
            <RankingCard class="ranking-card" :style="listStyle" />
            <PaneSplitter :aria-label="t('app.resizeListAria')" :title="t('app.resizeTitle')" @resize="resizeList" />
            <ChartCard />
          </div>
        </main>
      </div>
      <AboutPage v-if="isAbout" class="about-scroll" />
    </div>
    <p v-else-if="startError" class="start-error">{{ startError }}</p>
    <footer v-if="ready">
      <span>© {{ PRODUCT }} {{ COPYRIGHT_YEAR }}</span>
      <a
        :href="isAbout ? BASE_URL : `${BASE_URL}${PAGE_ABOUT}`" :aria-current="isAbout ? 'page' : undefined"
        :title="t('about.title')" @click.prevent="go(isAbout ? PAGE_MAIN : PAGE_ABOUT)"
      >{{ t("about.link") }}</a>
    </footer>
    <ProgressOverlay v-if="ready" />
  </div>
</template>

<style scoped>
/* Top bar, then settings pane and content side by side, then the footer. */
.page { display: grid; grid-template-rows: auto 1fr auto; height: 100%; }
.body { display: flex; min-height: 0; }
.content { flex: 1; min-width: 0; display: grid; grid-template-rows: auto 1fr; min-height: 0; }
.about-scroll { flex: 1; overflow-y: auto; }
/* Left pane width is set by the column splitter (--left-w). */
main { display: grid; grid-template-columns: var(--left-w) 12px 1fr; padding: 12px 16px; min-height: 0; }
.col { display: flex; flex-direction: column; gap: 12px; min-height: 0; }
/* Both columns are split by a drag handle, which takes the place of the gap. */
.left-col, .right-col { gap: 0; }
.ranking-card { flex: 0 1 48%; }
footer { display: flex; justify-content: space-between; gap: 16px; background: var(--theme-bg-overlay);
  border-top: 1px solid var(--theme-border-subtle); padding: 6px 16px; color: var(--theme-text-muted); }
footer a { color: var(--theme-text-secondary); text-decoration: none; }
footer a:hover { color: var(--theme-text-primary); text-decoration: underline; }
.start-error { padding: 24px; color: var(--theme-danger-text); }
@media (max-width: 1000px) {
  .page, .content { display: block; }
  .body { flex-direction: column; }
  main { grid-template-columns: 1fr; gap: 12px; }
  .left-col, .right-col { gap: 12px; }
}
</style>
