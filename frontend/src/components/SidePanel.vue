<script setup lang="ts">
// The settings pane on the left (like SailRouter's sidebar): station search
// and the map of all stations, period, lead time, view and the stations
// viewed last. Collapses to a thin strip; the choice is kept per browser.
import { ref, watch } from "vue";

import { SIDEBAR_STORAGE_KEY } from "../config";
import { useMapView } from "../composables/useMapView";
import { useText } from "../composables/useText";
import ComparisonSettings from "./ComparisonSettings.vue";
import RecentStations from "./RecentStations.vue";
import StationSearch from "./StationSearch.vue";

const { t } = useText();
const { openFullMap } = useMapView();
const collapsed = ref(localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1");

watch(collapsed, (value) => localStorage.setItem(SIDEBAR_STORAGE_KEY, value ? "1" : "0"));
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
      <button type="button" class="wide" :title="t('map.expandTitle')" @click="openFullMap()">{{ t("map.expand") }}</button>
    </section>

    <div v-if="!collapsed" class="body">
      <ComparisonSettings />
      <RecentStations />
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
.wide { width: 100%; }
.station { display: flex; flex-direction: column; gap: 8px; padding: 12px; border-bottom: 1px solid var(--theme-border-subtle);
  position: relative; z-index: 2; }
.station h3 { margin: 0; }
@media (max-width: 1000px) { .side:not(.collapsed) { width: 100%; border-right: 0; border-bottom: 1px solid var(--theme-border-subtle); } }
</style>
