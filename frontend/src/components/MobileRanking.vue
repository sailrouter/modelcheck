<script setup lang="ts">
// The phone layout's ranking: the quantities as chips, then one row per
// model with its rank, error and a bar as long as the error (the worst
// model's bar is full). Tapping a row shows its other numbers.
import { computed, ref } from "vue";

import type { ScoreRow } from "../api/client";
import { STATUS_OK } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useComparison } from "../composables/useComparison";
import { useSelection } from "../composables/useSelection";
import { chooseVariable, useTableOrder } from "../composables/useTableOrder";
import { useText } from "../composables/useText";
import { cellContent } from "../utils/cells";
import { fieldValue, hoursColumn } from "../utils/ranking";
import ModelSwatch from "./ModelSwatch.vue";
import TurnMark from "./TurnMark.vue";

const { t, varText } = useText();
const selection = useSelection();
const { variables, minObs } = useCatalogue();
const { rows } = useComparison();
const { columns, context, rankOf } = useTableOrder();
// The model whose numbers are open, or null.
const open = ref<string | null>(null);

const chips = computed(() => (selection.station.value?.variables ?? []).filter((id) => variables.value.has(id)));
const mainKey = computed(() => columns.value[0]?.key ?? "");
const worst = computed(() => {
  let out = 0;
  for (const row of rows.value) if (row.status === STATUS_OK) out = Math.max(out, errorOf(row));
  return out;
});

function errorOf(row: ScoreRow): number {
  const value = fieldValue(row, mainKey.value);
  return typeof value === "number" ? Math.abs(value) : 0;
}

function barWidth(row: ScoreRow): string {
  return `${worst.value > 0 ? (errorOf(row) / worst.value) * 100 : 0}%`;
}

function details(row: ScoreRow) {
  // The row's other numbers, each with its column's name, then the hours compared.
  const ctx = context.value;
  if (!ctx) return [];
  const cols = columns.value.slice(1).map((col) => ({ name: t(`ranking.col.${col.text}.name`), ...cellContent(row, col.key, ctx) }));
  const hours = hoursColumn(selection.isSci.value);
  return [...cols, { name: t(`ranking.col.${hours.text}.name`), text: String(row.n_obs), ci: null, turn: null }];
}

function toggle(model: string): void {
  open.value = open.value === model ? null : model;
}
</script>

<template>
  <section class="mobile-ranking">
    <div class="chips" role="tablist" :aria-label="t('var.tabsAria')">
      <button
        v-for="id in chips" :key="id" type="button" role="tab" :aria-selected="id === selection.variable.value"
        @click="chooseVariable(id)"
      >{{ varText(id, "label") }}</button>
    </div>
    <p v-if="rows.length" class="muted hint">{{ t("mobile.tapHint") }}</p>
    <ul>
      <li v-for="row in rows" :key="row.model" :class="{ best: row.status === STATUS_OK && rankOf(row) === 1 }">
        <button type="button" class="row" :aria-expanded="open === row.model" @click="toggle(row.model)">
          <span class="rank">{{ row.status === STATUS_OK ? rankOf(row) : "" }}</span>
          <span class="name"><ModelSwatch :model="row.model" />{{ row.label }}
            <span v-if="row.status === STATUS_OK" class="bar"><span :style="{ width: barWidth(row) }" /></span>
          </span>
          <span v-if="row.status === STATUS_OK && context" class="value">
            {{ cellContent(row, mainKey, context).text }}<TurnMark :turn="cellContent(row, mainKey, context).turn" />
          </span>
          <span v-else class="value muted">{{ t("ranking.collecting", { n: row.n_obs, min: minObs }) }}</span>
        </button>
        <dl v-if="open === row.model && row.status === STATUS_OK" class="details">
          <template v-for="d in details(row)" :key="d.name">
            <dt>{{ d.name }}</dt>
            <dd>{{ d.text }}<span v-if="d.ci" class="ci"> {{ d.ci }}</span><TurnMark :turn="d.turn" /></dd>
          </template>
        </dl>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.chips { display: flex; gap: 6px; overflow-x: auto; padding-bottom: 2px; scrollbar-width: none; }
.chips button { flex: none; padding: 6px 12px; border-radius: 9999px; font-weight: 500; background: var(--theme-bg-base);
  color: var(--theme-text-secondary); border: 1px solid var(--theme-border-subtle); }
.chips button[aria-selected="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
.hint { margin: 8px 0 2px; font-size: 12px; }
ul { list-style: none; margin: 0; padding: 0; }
li { border-bottom: 1px solid var(--theme-border-subtle); }
.row { width: 100%; display: grid; grid-template-columns: 22px 1fr auto; gap: 8px; align-items: center; padding: 10px 2px;
  background: none; border: 0; border-radius: 0; text-align: left; font-weight: 400; }
.row:hover { background: none; }
.rank { color: var(--theme-text-muted); text-align: center; font-variant-numeric: tabular-nums; }
.name { min-width: 0; color: var(--theme-text-primary); }
.bar { display: block; height: 4px; margin-top: 5px; border-radius: 2px; background: var(--theme-bg-hover); }
.bar span { display: block; height: 100%; border-radius: 2px; background: var(--accent-hover); }
.value { font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
li.best .rank, li.best .value { color: var(--best); }
li.best .bar span { background: var(--best); }
.details { display: grid; grid-template-columns: auto 1fr; gap: 4px 12px; margin: 0 0 10px 30px; font-size: 13px; }
dt { color: var(--theme-text-muted); }
dd { margin: 0; color: var(--theme-text-secondary); font-variant-numeric: tabular-nums; }
</style>
