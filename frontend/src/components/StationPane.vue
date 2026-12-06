<script setup lang="ts">
// The left pane: one card with two tabs, the station (map and position) and
// its local situation (SR.Intelligence's explanation). Both stay loaded and
// are only hidden, so the map is not rebuilt and a running explanation goes
// on while the other tab is open.
import { PANE_EXPLAIN, PANE_STATION, PANE_TABS } from "../config";
import { usePane } from "../composables/usePane";
import { useText } from "../composables/useText";
import ExplainTab from "./ExplainTab.vue";
import StationTab from "./StationTab.vue";

const { t } = useText();
const { paneTab: tab } = usePane();
</script>

<template>
  <section class="card station-pane">
    <div class="tabs" role="tablist" :aria-label="t('pane.aria')">
      <button
        v-for="name in PANE_TABS" :key="name" type="button" role="tab" :aria-selected="name === tab"
        @click="tab = name"
      >{{ t(`pane.${name}`) }}</button>
    </div>
    <StationTab v-show="tab === PANE_STATION" role="tabpanel" />
    <ExplainTab v-show="tab === PANE_EXPLAIN" role="tabpanel" />
  </section>
</template>

<style scoped>
.station-pane { flex: 1; display: flex; flex-direction: column; gap: 10px; min-height: 0; }
@media (max-width: 1000px) { .station-pane { min-height: 420px; } }
</style>
