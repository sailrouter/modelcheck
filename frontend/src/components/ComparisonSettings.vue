<script setup lang="ts">
// What is compared: the period, the lead time and the view. In the settings
// pane on the left, and in the phone layout's settings sheet.
import { PERIOD_DAYS, VIEW_EASY, VIEW_SCI, type View } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";

const { t } = useText();
const { buckets } = useCatalogue();
const selection = useSelection();
const VIEWS: View[] = [VIEW_EASY, VIEW_SCI];

function setDays(days: number): void {
  selection.days.value = days;
  selection.zoom.value = null;
}
</script>

<template>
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
</template>

<style scoped>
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
.hint { margin: 6px 0 0; font-size: 12px; line-height: 1.4; }
</style>
