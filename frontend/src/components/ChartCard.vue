<script setup lang="ts">
// The chart card: the time series, or in the scientific view one of the
// analysis charts (tabs), with CSV export; below it the legend, which shows
// and hides models like the list's checkboxes.
import { computed, ref, watch } from "vue";

import { CHART_TAB_TIME, CHART_TABS, CSV_FILE_PREFIX } from "../config";
import { useComparison } from "../composables/useComparison";
import { useElementSize } from "../composables/useElementSize";
import { useModels } from "../composables/useModels";
import { useNarrow } from "../composables/useNarrow";
import { useSelection } from "../composables/useSelection";
import { useTableOrder } from "../composables/useTableOrder";
import { useText } from "../composables/useText";
import { dataLines, download, scoreLines } from "../utils/csv";
import { inOrder } from "../utils/ranking";
import type { Tip } from "../utils/tooltip";
import ChartTooltip from "./charts/ChartTooltip.vue";
import DiurnalChart from "./charts/DiurnalChart.vue";
import LeadChart from "./charts/LeadChart.vue";
import ScatterChart from "./charts/ScatterChart.vue";
import TaylorChart from "./charts/TaylorChart.vue";
import TimeSeriesChart from "./charts/TimeSeriesChart.vue";
import ModelSwatch from "./ModelSwatch.vue";

const { t, varText } = useText();
const selection = useSelection();
const { scores, series } = useComparison();
const { labelFor, modelTooltip } = useModels();
const box = ref<HTMLElement | null>(null);
const { width, height } = useElementSize(box);
const tip = ref<Tip | null>(null);
const { order } = useTableOrder();
// The phone layout: the hint names the touch gestures instead of mouse and wheel.
const { narrow } = useNarrow();

// The easy view only has the time series.
const tab = computed(() => (selection.isSci.value ? selection.chartTab.value : CHART_TAB_TIME));
// The models in the list's order: the legend and every hover box follow the table above.
const modelIds = computed(() => inOrder(Object.keys(series.value?.models ?? {}), order.value));
const shown = computed(() => modelIds.value.filter((id) => !selection.hidden.has(id)));
const title = computed(() => {
  const id = selection.currentVar.value?.id ?? "";
  const value = varText(id, "inline");
  return tab.value === CHART_TAB_TIME ? t("chart.title", { value }) : t(`sci.title.${tab.value}`, { value });
});
const titleHint = computed(() => (tab.value === CHART_TAB_TIME
  ? varText(selection.currentVar.value?.id ?? "", "description") : t(`sci.about.${tab.value}`)));

watch([tab, series, () => selection.hidden.size], () => { tip.value = null; });

function toggle(id: string): void {
  if (selection.hidden.has(id)) selection.hidden.delete(id);
  else selection.hidden.add(id);
}

function showNone(): void {
  for (const m of selection.station.value?.models ?? []) selection.hidden.add(m.id);
}

function fileStem(): string {
  return `${CSV_FILE_PREFIX}_${selection.stationId.value}_${selection.variable.value}_${selection.days.value}d`;
}

function exportScores(): void {
  if (scores.value) download(`${fileStem()}_scores.csv`, scoreLines(scores.value, selection.unit.value, selection.isWind.value));
}

function exportData(): void {
  const s = series.value;
  if (!s) return;
  // dataLines writes the models in the series' own order; the labels must match it.
  const labels = Object.keys(s.models).map(labelFor);
  download(`${fileStem()}_lead${s.bucket[0]}-${s.bucket[1]}h_data.csv`, dataLines(s, labels, selection.isWind.value));
}
</script>

<template>
  <section class="card chart-card">
    <div v-if="selection.isSci.value" class="tabs chart-tabs" role="tablist" :aria-label="t('sci.tabsAria')">
      <button
        v-for="name in CHART_TABS" :key="name" type="button" role="tab" :aria-selected="name === selection.chartTab.value"
        :title="t(`sci.about.${name}`)" @click="selection.chartTab.value = name"
      >{{ t(`sci.tab.${name}`) }}</button>
    </div>
    <div class="head">
      <h2 :title="titleHint">{{ title }}</h2>
      <span v-if="tab === CHART_TAB_TIME" class="muted">{{ t(narrow ? "chart.hintTouch" : "chart.hint") }}
        <button v-if="selection.zoom.value" type="button" class="btn-small" @click="selection.zoom.value = null">
          {{ t("chart.resetZoom") }}
        </button>
      </span>
      <span v-if="selection.isSci.value" class="export">
        <button type="button" class="btn-small" :title="t('share.csvScoresTitle')" @click="exportScores">{{ t("share.csvScores") }}</button>
        <button type="button" class="btn-small" :title="t('share.csvDataTitle')" @click="exportData">{{ t("share.csvData") }}</button>
      </span>
    </div>
    <div ref="box" class="chart-box">
      <template v-if="series && width > 0 && height > 0">
        <TimeSeriesChart v-if="tab === CHART_TAB_TIME" :series="series" :models="shown" :width="width" :height="height" @hover="tip = $event" />
        <LeadChart v-else-if="tab === 'lead'" :scores="scores" :models="shown" :width="width" :height="height" @hover="tip = $event" />
        <ScatterChart v-else-if="tab === 'scatter'" :series="series" :models="shown" :width="width" :height="height" @hover="tip = $event" />
        <DiurnalChart v-else-if="tab === 'diurnal'" :series="series" :models="shown" :width="width" :height="height" @hover="tip = $event" />
        <TaylorChart v-else :series="series" :models="shown" :width="width" :height="height" @hover="tip = $event" />
      </template>
      <ChartTooltip :tip="tip" :width="width" :height="height" />
    </div>
    <div class="legend">
      <button type="button" class="btn-small" @click="selection.hidden.clear()">{{ t("chart.all") }}</button>
      <button type="button" class="btn-small" @click="showNone">{{ t("chart.none") }}</button>
      <label v-for="id in modelIds" :key="id" :title="modelTooltip(id)">
        <input type="checkbox" :checked="!selection.hidden.has(id)" @change="toggle(id)">
        <ModelSwatch :model="id" />{{ labelFor(id) }}
      </label>
    </div>
  </section>
</template>

<style scoped>
.chart-card { flex: 1; display: flex; flex-direction: column; }
.chart-tabs { margin: -4px 0 6px; }
.chart-tabs button { padding: 4px 10px; }
.head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 2px 12px; margin-bottom: 4px; }
h2 { margin: 0; font-size: 13px; font-weight: 600; color: var(--theme-text-primary); }
.export { display: inline-flex; gap: 4px; margin-left: auto; }
.chart-box { flex: 1; min-height: 160px; position: relative; }
.legend { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; margin-top: 8px; color: var(--theme-text-secondary); }
.legend label { cursor: pointer; }
input[type="checkbox"] { margin: 0 6px 0 0; vertical-align: middle; }
@media (max-width: 1000px) { .chart-box { height: 300px; flex: none; } }
</style>
