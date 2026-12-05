<script setup lang="ts">
// The ranking list: one tab per quantity the station measures, then every
// model's scores in the chosen lead bucket. Columns sort on click; a row's
// checkbox (or the row) shows or hides the model in the chart.
import { computed } from "vue";

import type { ScoreRow } from "../api/client";
import { type Column, COL_MODEL, SORT_MARK_DOWN, SORT_MARK_UP, STATUS_OK } from "../config";
import { useComparison } from "../composables/useComparison";
import { useModels } from "../composables/useModels";
import { useSelection } from "../composables/useSelection";
import { useCatalogue } from "../composables/useCatalogue";
import { useText } from "../composables/useText";
import { cellContent, type CellContext } from "../utils/cells";
import { allColumns, columnByKey, compareRows, headColumns, hoursColumn, nextSort, positions } from "../utils/ranking";
import ModelSwatch from "./ModelSwatch.vue";
import TurnMark from "./TurnMark.vue";

const { t, locale, varText } = useText();
const selection = useSelection();
const { variables, minObs } = useCatalogue();
const { rows, loadError } = useComparison();
const { modelTooltip } = useModels();

const columns = computed(() => headColumns(selection.isSci.value, selection.isWind.value, selection.isDirection.value));
const hours = computed(() => hoursColumn(selection.isSci.value));
const sortColumn = computed(() => columnByKey(allColumns(columns.value, selection.isSci.value), selection.sort.value.key));
const ranks = computed(() => positions(rows.value));
const sorted = computed(() => {
  const col = sortColumn.value;
  if (!col) return rows.value;
  return [...rows.value].sort((a, b) => compareRows(a, b, col, selection.sort.value.desc, locale.value));
});
const context = computed<CellContext | null>(() => {
  const v = selection.currentVar.value;
  return v ? { wind: selection.isWind.value, direction: selection.isDirection.value, v, unit: selection.unit.value } : null;
});
const allShown = computed(() => rows.value.length > 0 && selection.hidden.size === 0);
const someHidden = computed(() => selection.hidden.size > 0 && selection.hidden.size < rows.value.length);
const tabs = computed(() => (selection.station.value?.variables ?? []).filter((id) => variables.value.has(id)));

function rankOf(row: ScoreRow): number | string {
  // Scientific view: the shared rank (equal within the noise); else the position.
  return (selection.isSci.value ? row.rank : ranks.value.get(row.model)) ?? "";
}

function cellsOf(row: ScoreRow, ctx: CellContext) {
  // The row's value cells, in column order.
  return columns.value.map((col) => ({ key: col.key, ...cellContent(row, col.key, ctx) }));
}

function sortMark(col: Column): string {
  if (selection.sort.value.key !== col.key) return "";
  return selection.sort.value.desc ? SORT_MARK_DOWN : SORT_MARK_UP;
}

function ariaSort(col: Column): "ascending" | "descending" | "none" {
  if (selection.sort.value.key !== col.key) return "none";
  return selection.sort.value.desc ? "descending" : "ascending";
}

function toggle(model: string): void {
  if (selection.hidden.has(model)) selection.hidden.delete(model);
  else selection.hidden.add(model);
}

function toggleAll(event: Event): void {
  if ((event.target as HTMLInputElement).checked) selection.hidden.clear();
  else for (const m of selection.station.value?.models ?? []) selection.hidden.add(m.id);
}

function onRowClick(event: MouseEvent, model: string): void {
  // The checkbox and its label toggle on their own.
  if (!(event.target as HTMLElement).closest("label")) toggle(model);
}

function selectVariable(id: string): void {
  if (id === selection.variable.value) return;
  selection.variable.value = id;
  // A sort by a column the new quantity lacks falls back to the ranking.
  if (!columnByKey(allColumns(columns.value, selection.isSci.value), selection.sort.value.key)) {
    selection.sort.value = { key: null, desc: false };
  }
}
</script>

<template>
  <section class="card ranking">
    <div class="tabs var-tabs" role="tablist" :aria-label="t('var.tabsAria')">
      <button
        v-for="id in tabs" :key="id" type="button" role="tab" :aria-selected="id === selection.variable.value"
        :title="varText(id, 'description')" @click="selectVariable(id)"
      >{{ varText(id, "label") }}</button>
    </div>
    <div class="scroll">
      <table :class="{ sci: selection.isSci.value }">
        <thead>
          <tr>
            <th :title="t('ranking.rankTitle')">#</th>
            <th :aria-sort="ariaSort(COL_MODEL)">
              <input
                type="checkbox" :checked="allShown" :indeterminate="someHidden" :title="t('ranking.toggleAllTitle')"
                @change="toggleAll"
              >
              <button type="button" class="sort" :data-active="selection.sort.value.key === COL_MODEL.key"
                :title="t(`ranking.col.${COL_MODEL.text}.title`) + t('ranking.sortHint')"
                @click="selection.sort.value = nextSort(selection.sort.value, COL_MODEL)"
              >{{ t(`ranking.col.${COL_MODEL.text}.name`) }}{{ sortMark(COL_MODEL) }}</button>
            </th>
            <th v-for="col in [...columns, hours]" :key="col.key" class="num" :aria-sort="ariaSort(col)">
              <button type="button" class="sort" :data-active="selection.sort.value.key === col.key"
                :title="t(`ranking.col.${col.text}.title`) + t('ranking.sortHint')"
                @click="selection.sort.value = nextSort(selection.sort.value, col)"
              >{{ t(`ranking.col.${col.text}.name`) }}{{ sortMark(col) }}</button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loadError">
            <td :colspan="columns.length + 3" class="muted">{{ t("ranking.loadFailed", { error: loadError }) }}</td>
          </tr>
          <tr v-else-if="!sorted.length">
            <td :colspan="columns.length + 3" class="muted">{{ t("ranking.noForecasts") }}</td>
          </tr>
          <tr
            v-for="row in sorted" :key="row.model" class="row" :class="{ best: row.status === STATUS_OK && rankOf(row) === 1 }"
            @click="onRowClick($event, row.model)"
          >
            <td>{{ row.status === STATUS_OK ? rankOf(row) : "" }}</td>
            <td>
              <label :title="modelTooltip(row.model)">
                <input type="checkbox" :checked="!selection.hidden.has(row.model)" @change="toggle(row.model)">
                <ModelSwatch :model="row.model" />{{ row.label }}
              </label>
            </td>
            <template v-if="row.status === STATUS_OK && context">
              <td v-for="cell in cellsOf(row, context)" :key="cell.key" class="num">
                {{ cell.text }}<span v-if="cell.ci" class="ci"> {{ cell.ci }}</span><TurnMark :turn="cell.turn" />
              </td>
            </template>
            <td v-else class="num muted" :colspan="columns.length">
              {{ t("ranking.collecting", { n: row.n_obs, min: minObs }) }}
            </td>
            <td class="num">{{ row.n_obs }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.ranking { display: flex; flex-direction: column; overflow: hidden; }
.var-tabs { flex: none; margin: -4px 0 8px; }
.scroll { flex: 1; min-height: 0; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 4px 8px; white-space: nowrap; }
th { color: var(--theme-text-muted); font-weight: 600; position: sticky; top: 0; z-index: 1;
  background: var(--theme-bg-base); border-bottom: 1px solid var(--theme-border-subtle); }
td { border-top: 1px solid var(--theme-border-subtle); color: var(--theme-text-secondary); }
tbody tr:first-child td { border-top: 0; }
/* Vertical lines between the columns (none at the table's outer edges). */
th + th, td + td { border-left: 1px solid var(--theme-border-subtle); }
.num { text-align: center; }
/* The rank column: narrow, centred like the numbers. */
th:first-child, td:first-child { text-align: center; }
.sci td.num { font-family: var(--mono); font-size: 12px; }
.sort { border: 0; background: none; padding: 0; color: inherit; font-weight: 600; }
.sort:hover { background: none; color: var(--theme-text-primary); }
.sort[data-active="true"] { color: var(--theme-text-primary); }
tr.best td { color: var(--best); font-weight: 600; }
label { cursor: pointer; color: var(--theme-text-primary); }
input[type="checkbox"] { margin: 0 6px 0 0; vertical-align: middle; }
.row { cursor: pointer; }
.row:hover td { background: color-mix(in oklab, var(--theme-bg-hover) 40%, transparent); }
</style>
