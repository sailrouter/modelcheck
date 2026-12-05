<script setup lang="ts">
// The large map's selector: one switch per kind of station (with its marker
// colour) and one per data provider, each with how many stations it holds.
import { computed } from "vue";

import { MAP_SOURCES, MARKER_FILL, MARKER_KINDS } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useMapFilter } from "../composables/useMapFilter";
import { useText } from "../composables/useText";

const { t, kindText } = useText();
const catalogue = useCatalogue();
const { hiddenKinds, hiddenSources, toggleKind, toggleSource } = useMapFilter();

const counts = computed(() => {
  const out = new Map<string, number>();
  for (const s of catalogue.stations.value) {
    out.set(`kind:${s.kind}`, (out.get(`kind:${s.kind}`) ?? 0) + 1);
    out.set(`source:${s.source}`, (out.get(`source:${s.source}`) ?? 0) + 1);
  }
  return out;
});
</script>

<template>
  <div class="filter">
    <div class="group" role="group" :aria-label="t('map.kinds')">
      <span class="label">{{ t("map.kinds") }}</span>
      <button
        v-for="kind in MARKER_KINDS" :key="kind" type="button" class="chip" :title="t('map.filterTitle')"
        :aria-pressed="!hiddenKinds.includes(kind)" @click="toggleKind(kind)"
      >
        <i :style="{ background: MARKER_FILL[kind] }" />{{ kindText(kind) }}
        <span class="count">{{ counts.get(`kind:${kind}`) ?? 0 }}</span>
      </button>
    </div>
    <div class="group" role="group" :aria-label="t('map.sources')">
      <span class="label">{{ t("map.sources") }}</span>
      <button
        v-for="source in MAP_SOURCES" :key="source" type="button" class="chip" :title="t('map.filterTitle')"
        :aria-pressed="!hiddenSources.includes(source)" @click="toggleSource(source)"
      >
        {{ t(`map.source.${source}`) }}
        <span class="count">{{ counts.get(`source:${source}`) ?? 0 }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.filter { display: flex; flex-direction: column; gap: 6px; }
.group { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.label { min-width: 70px; color: var(--theme-text-muted); font-size: 12px; }
.chip { display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px; font-size: 12px; font-weight: 400;
  border-radius: 9999px; background: var(--theme-bg-elevated); color: var(--theme-text-muted);
  border: 1px solid var(--theme-border-subtle); }
.chip[aria-pressed="true"] { color: var(--theme-text-primary); border-color: var(--theme-border-strong); }
.chip[aria-pressed="false"] { opacity: 0.55; text-decoration: line-through; }
.chip i { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.count { color: var(--theme-text-muted); font-variant-numeric: tabular-nums; }
</style>
