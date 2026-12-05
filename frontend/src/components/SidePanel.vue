<script setup lang="ts">
// The settings pane on the left (like SailRouter's sidebar): station search
// and the map of all stations, period, lead time, view and the shareable
// link. Collapses to a thin strip; the choice is kept per browser.
import { ref, watch } from "vue";

import { COPIED_MS, PERIOD_DAYS, SIDEBAR_STORAGE_KEY, VIEW_EASY, VIEW_SCI, type View } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useMapView } from "../composables/useMapView";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";
import StationSearch from "./StationSearch.vue";

const { t } = useText();
const { buckets } = useCatalogue();
const selection = useSelection();
const { openFullMap } = useMapView();
const VIEWS: View[] = [VIEW_EASY, VIEW_SCI];
const collapsed = ref(localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1");

watch(collapsed, (value) => localStorage.setItem(SIDEBAR_STORAGE_KEY, value ? "1" : "0"));

function setDays(days: number): void {
  selection.days.value = days;
  selection.zoom.value = null;
}

// --- Copy link ----------------------------------------------------------------------
const copyLabel = ref<string | null>(null);

function showCopied(key: string): void {
  copyLabel.value = t(key);
  window.setTimeout(clearCopied, COPIED_MS);
}

function clearCopied(): void {
  copyLabel.value = null;
}

async function copyLink(): Promise<void> {
  try {
    await navigator.clipboard.writeText(location.href);
    showCopied("share.copied");
  } catch {
    // The browser refused the clipboard: the address bar holds the link anyway.
    showCopied("share.copyFailed");
  }
}
</script>

<template>
  <aside class="side" :class="{ collapsed }">
    <div class="strip">
      <h2 v-if="!collapsed" class="card-title">{{ t("sidebar.heading") }}</h2>
      <button
        type="button" class="ghost toggle" :title="collapsed ? t('sidebar.expand') : t('sidebar.collapse')"
        :aria-label="collapsed ? t('sidebar.expand') : t('sidebar.collapse')" :aria-expanded="!collapsed"
        @click="collapsed = !collapsed"
      >{{ collapsed ? "›" : "‹" }}</button>
    </div>

    <!-- Outside the scrolling part, so the search's drop-down is not cut off. -->
    <section v-if="!collapsed" class="station">
      <h3>{{ t("sidebar.station") }}</h3>
      <StationSearch />
      <button type="button" class="wide" :title="t('map.expandTitle')" @click="openFullMap">{{ t("map.expand") }}</button>
    </section>

    <div v-if="!collapsed" class="body">
      <section>
        <h3>{{ t("sidebar.comparison") }}</h3>
        <div class="field" :title="t('header.periodTitle')">
          <span class="label">{{ t("header.period") }}</span>
          <div class="segmented fill">
            <button
              v-for="d in PERIOD_DAYS" :key="d" type="button" :aria-pressed="selection.days.value === d"
              @click="setDays(d)"
            >{{ t(`header.days${d}`) }}</button>
          </div>
        </div>
        <div class="field" :title="t('header.leadTitle')">
          <span class="label">{{ t("sidebar.lead") }}</span>
          <div class="grid-buttons">
            <button
              v-for="(b, i) in buckets" :key="i" type="button" :aria-pressed="selection.bucket.value === i + 1"
              @click="selection.bucket.value = i + 1"
            >{{ b[0] }}–{{ b[1] }} h</button>
          </div>
        </div>
      </section>

      <section>
        <h3>{{ t("view.aria") }}</h3>
        <div class="segmented fill" role="group" :aria-label="t('view.aria')">
          <button
            v-for="v in VIEWS" :key="v" type="button" :aria-pressed="selection.view.value === v"
            :title="t(v === VIEW_SCI ? 'view.sciTitle' : 'view.easyTitle')" @click="selection.setView(v)"
          >{{ t(v === VIEW_SCI ? "view.sci" : "view.easy") }}</button>
        </div>
        <p class="muted hint">{{ t(selection.view.value === VIEW_SCI ? "view.sciTitle" : "view.easyTitle") }}</p>
      </section>

      <section>
        <h3>{{ t("sidebar.share") }}</h3>
        <button type="button" class="wide" :title="t('share.copyTitle')" @click="copyLink">
          {{ copyLabel ?? t("share.copy") }}
        </button>
      </section>
    </div>
  </aside>
</template>

<style scoped>
.side { width: 320px; display: flex; flex-direction: column; min-height: 0; background: var(--theme-bg-overlay);
  border-right: 1px solid var(--theme-border-subtle); transition: width .2s; }
.side.collapsed { width: 48px; }
.strip { display: flex; align-items: center; justify-content: space-between; padding: 10px 12px;
  border-bottom: 1px solid var(--theme-border-subtle); }
.strip h2 { margin: 0; }
.toggle { padding: 2px 8px; font-size: 16px; line-height: 1; }
.body { flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 18px; }
h3 { margin: 0 0 8px; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .025em;
  color: var(--theme-text-muted); }
.field { display: flex; flex-direction: column; gap: 4px; margin-bottom: 10px; }
.label { color: var(--theme-text-secondary); }
.fill { display: flex; width: 100%; }
.fill button { flex: 1; padding: 4px 6px; }
.grid-buttons { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
.grid-buttons button { padding: 4px 2px; font-weight: 400; font-size: 12px; background: var(--theme-bg-elevated);
  color: var(--theme-text-secondary); border-color: var(--theme-border-strong); }
.grid-buttons button[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
.wide { width: 100%; }
.hint { margin: 6px 0 0; font-size: 12px; line-height: 1.4; }
.station { display: flex; flex-direction: column; gap: 8px; padding: 12px; border-bottom: 1px solid var(--theme-border-subtle);
  position: relative; z-index: 2; }
.station h3 { margin: 0; }
@media (max-width: 1000px) { .side:not(.collapsed) { width: 100%; border-right: 0; border-bottom: 1px solid var(--theme-border-subtle); } }
</style>
