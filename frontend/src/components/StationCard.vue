<script setup lang="ts">
// The station card: its map, the description by SR.Intelligence, the note
// (curated, or built from kind and distance), and in the scientific view
// the method box.
import { computed, defineAsyncComponent } from "vue";

import { useComparison } from "../composables/useComparison";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";
import MethodBox from "./MethodBox.vue";
import WheelSpinner from "./WheelSpinner.vue";

// The map library is most of the page's code: loaded as its own file, after the rest.
const StationMap = defineAsyncComponent(() => import("./StationMap.vue"));

const { t, tOr } = useText();
const { station, stationId, openError, isSci } = useSelection();
const { describing } = useComparison();

const note = computed(() => {
  const s = station.value;
  if (openError.value) return t("station.openFailed", { error: openError.value });
  if (!s) return "";
  if (s.silent) return t("station.silent");
  const base = s.curated
    ? tOr(`note.station.${s.id}`, s.note)
    : tOr(`note.kind.${s.kind}`, s.note, { km: s.coast_km.toFixed(1), owner: s.operator || "NDBC" });
  return s.short_record ? `${base} ${t("station.shortRecord")}` : base;
});
</script>

<template>
  <section class="card station-card">
    <StationMap />
    <div class="info">
      <p v-if="station?.description" class="description">
        {{ station.description }} <span class="ai-label">{{ t("station.aiLabel") }}</span>
      </p>
      <WheelSpinner v-else-if="describing === stationId" class="description" />
      <div class="note">{{ note }}</div>
      <MethodBox v-if="isSci" />
    </div>
  </section>
</template>

<style scoped>
/* The map grows and shrinks with the card (left pane splitter); the text below scrolls when short of room. */
.station-card { display: flex; flex-direction: column; min-height: 0; }
.info { margin-top: 8px; flex: 0 1 auto; min-height: 0; overflow-y: auto; }
.description { margin: 0 0 6px; line-height: 1.5; color: var(--theme-text-primary); }
.note { color: var(--theme-text-secondary); }
</style>
