<script setup lang="ts">
// The station being looked at: name, code and its facts in one line.
import { computed } from "vue";

import { SOURCE_COPERNICUS, STANDARD_HEIGHT_M } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";

const { t, kindText, regionText, coordText, countryName } = useText();
const { station } = useSelection();
const { tracked } = useCatalogue();

const facts = computed(() => {
  // Kind · data source (Copernicus) · country · sea area · position · height · distance from the sea · anemometer.
  const s = station.value;
  if (!s) return "";
  const parts = [kindText(s.kind)];
  if (s.source === SOURCE_COPERNICUS) parts.push(t("station.copernicus"));
  const country = countryName(s.country);
  if (country) parts.push(country);
  parts.push(regionText(s.region), coordText(s.lat, s.lon));
  if (s.elevation_m !== null) {
    parts.push(s.elevation_m === 0 ? t("station.atSeaLevel") : t("station.aboveSeaLevel", { m: Math.round(s.elevation_m) }));
  }
  parts.push(s.coast_km > 0 ? t("station.fromSea", { km: s.coast_km.toFixed(1) }) : t("station.atSea"));
  if (s.height_m !== STANDARD_HEIGHT_M) parts.push(t("station.anemometer", { m: s.height_m.toFixed(1) }));
  return parts.join(" · ");
});
</script>

<template>
  <section class="station-head" aria-live="polite">
    <template v-if="station">
      <h2>{{ station.name }}<span class="code">{{ station.id }}</span></h2>
      <div class="facts">
        {{ facts }}
        <span v-if="tracked.includes(station.id)" class="badge">{{ t("station.trackedBadge") }}</span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.station-head { padding: 12px 16px 0; min-height: 50px; }
h2 { margin: 0; font-size: 16px; line-height: 24px; font-weight: 600; }
.code { font-family: var(--mono); font-size: 13px; font-weight: 400; color: var(--theme-text-secondary);
  background: var(--theme-bg-hover); padding: 2px 6px; border-radius: 4px; margin-left: 8px; vertical-align: 2px; }
.facts { margin-top: 2px; color: var(--theme-text-secondary); }
.badge { display: inline-block; padding: 1px 8px; border-radius: 9999px; margin-left: 6px;
  border: 1px solid var(--theme-ok-border); background: var(--theme-ok-surface); color: var(--theme-ok-text);
  font-weight: 600; }
</style>
