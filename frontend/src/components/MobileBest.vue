<script setup lang="ts">
// The phone layout's answer, first thing on the page: which model came
// closest at this station, for the chosen quantity, period and lead time.
import { computed } from "vue";

import { STATUS_OK } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useComparison } from "../composables/useComparison";
import { useSelection } from "../composables/useSelection";
import { useTableOrder } from "../composables/useTableOrder";
import { useText } from "../composables/useText";
import { cellContent } from "../utils/cells";

const { t, varText } = useText();
const selection = useSelection();
const { buckets } = useCatalogue();
const { rows, loadError } = useComparison();
const { columns, context } = useTableOrder();

// The server lists the models best first.
const best = computed(() => rows.value.find((row) => row.status === STATUS_OK) ?? null);
const summary = computed(() => {
  const row = best.value;
  const col = columns.value[0];
  const bucket = buckets.value[selection.bucket.value - 1];
  if (!row || !col || !context.value || !bucket) return "";
  return t("mobile.bestText", {
    quantity: varText(selection.variable.value, "label"), error: cellContent(row, col.key, context.value).text,
    days: selection.days.value, from: bucket[0] ?? "", to: bucket[1] ?? "",
  });
});
</script>

<template>
  <section class="best" aria-live="polite">
    <template v-if="best">
      <div class="kicker">{{ t("mobile.bestTitle") }}</div>
      <div class="model">{{ best.label }}</div>
      <div class="summary">{{ summary }}</div>
    </template>
    <div v-else-if="loadError" class="summary">{{ t("ranking.loadFailed", { error: loadError }) }}</div>
    <div v-else-if="selection.station.value" class="summary">{{ t("mobile.noBest") }}</div>
  </section>
</template>

<style scoped>
.best { border-radius: 12px; padding: 14px 16px; color: #f1f5f9;
  background: linear-gradient(135deg, var(--accent), color-mix(in oklab, var(--accent) 35%, #0f172a)); }
.kicker { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; opacity: .85; }
.model { margin: 2px 0 4px; font-size: 22px; font-weight: 700; line-height: 1.2; }
.summary { font-size: 13px; line-height: 1.45; opacity: .92; }
</style>
