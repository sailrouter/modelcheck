<script setup lang="ts">
// Scientific view: how the comparison is made, with its numbers (taken
// from the server, so the text always matches what is computed). A button
// opens it as an overlay; ✕, Esc or a click outside closes it.
import { computed, onBeforeUnmount, ref, watch } from "vue";

import { METHOD_LINES } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useComparison } from "../composables/useComparison";
import { useStatus } from "../composables/useStatus";
import { useText } from "../composables/useText";
import { isoMinute } from "../utils/format";

const { t } = useText();
const { method } = useCatalogue();
const { scores, rows } = useComparison();
const { finishedAt } = useStatus();
const open = ref(false);

const params = computed(() => {
  const m = method.value;
  let hours = 0;
  for (const row of rows.value) hours = Math.max(hours, row.n_obs);
  const s = scores.value;
  return {
    tol: m?.tolerance_min ?? "", z0: m?.roughness_m ?? "", h: m?.target_height_m ?? "", delay: m?.delay_h ?? "",
    kn: m?.direction_min_kn ?? "", n: m?.min_hours ?? "", obs: m?.obs_interval_min ?? "",
    fc: m?.forecast_interval_h ?? "", pct: m?.ci_percent ?? "", hours,
    period: s ? `${isoMinute(s.since)} – ${isoMinute(s.until)} UTC` : "–",
    updated: finishedAt.value ? `${isoMinute(finishedAt.value)} UTC` : "–",
  };
});

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") open.value = false;
}

watch(open, (isOpen) => {
  if (isOpen) document.addEventListener("keydown", onKey);
  else document.removeEventListener("keydown", onKey);
});
onBeforeUnmount(() => document.removeEventListener("keydown", onKey));
</script>

<template>
  <button type="button" class="btn-small method-button" @click="open = true">{{ t("method.title") }}</button>
  <Teleport to="body">
    <div v-if="open" class="overlay" @click.self="open = false">
      <div class="card method" role="dialog" aria-modal="true" aria-labelledby="method-title">
        <div class="head">
          <h2 id="method-title">{{ t("method.title") }}</h2>
          <button type="button" class="ghost" :title="t('method.close')" :aria-label="t('method.close')" @click="open = false">✕</button>
        </div>
        <p class="sample">{{ t("method.sample", params) }}</p>
        <ul>
          <li v-for="key in METHOD_LINES" :key="key">{{ t(`method.${key}`, params) }}</li>
        </ul>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.method-button { margin-top: 8px; }
.overlay { position: fixed; inset: 0; z-index: 2000; display: flex; align-items: center; justify-content: center;
  background: rgb(0 0 0 / .5); backdrop-filter: blur(2px); padding: 16px; }
.method { width: min(680px, 100%); max-height: calc(100vh - 32px); overflow-y: auto; box-shadow: var(--shadow-2xl);
  padding: 16px 20px; color: var(--theme-text-secondary); line-height: 1.5; }
.head { display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding-bottom: 8px; border-bottom: 1px solid var(--theme-border-subtle); }
h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--theme-text-primary); }
.head button { padding: 2px 8px; }
.sample { margin: 10px 0 0; font-family: var(--mono); font-size: 12px; color: var(--theme-text-primary); }
ul { margin: 8px 0 0; padding-left: 18px; list-style: disc; }
li { margin-bottom: 4px; }
</style>
