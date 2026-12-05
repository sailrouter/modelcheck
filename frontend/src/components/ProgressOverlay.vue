<script setup lang="ts">
// Download progress: a card in the centre of the page while the server
// loads data; "Continue in the background" moves it into the top bar.
import { computed } from "vue";

import { PERCENT } from "../config";
import { useStatus } from "../composables/useStatus";
import { useText } from "../composables/useText";
import WheelSpinner from "./WheelSpinner.vue";

const { t, tOr } = useText();
const { status, dismissedRun, sendToBackground } = useStatus();

const open = computed(() => status.value !== null && status.value.busy && status.value.started_at !== dismissedRun.value);
const pct = computed(() => (status.value?.total ? Math.round((PERCENT * status.value.done) / status.value.total) : 0));
const phase = computed(() => tOr(`progress.phase.${status.value?.phase ?? ""}.title`, t("progress.loading")));
const explain = computed(() => tOr(`progress.phase.${status.value?.phase ?? ""}.explain`, ""));
const current = computed(() => {
  // "Measurements · Rijeka Arpt (LDRI)": the step in the page language, then the station.
  const s = status.value;
  if (!s?.current) return "";
  return s.step ? `${tOr(`progress.step.${s.step}`, s.step)} · ${s.current}` : s.current;
});
</script>

<template>
  <div v-if="open && status" class="overlay" role="dialog" aria-modal="false" aria-labelledby="po-title">
    <div class="po-card">
      <div class="po-head">
        <WheelSpinner />
        <h2 id="po-title">{{ phase }}</h2>
      </div>
      <div class="po-body">
        <p class="explain">{{ explain }}</p>
        <div class="track"><div class="fill" :style="{ width: `${pct}%` }" /></div>
        <div class="meta">
          <strong>{{ t("progress.count", { done: status.done, total: status.total }) }}</strong>
          <span class="muted current">{{ current }}</span>
        </div>
        <div class="actions">
          <button type="button" @click="sendToBackground">{{ t("progress.continue") }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.overlay { position: fixed; inset: 0; z-index: 2000; display: flex; align-items: center; justify-content: center;
  background: rgb(0 0 0 / .6); backdrop-filter: blur(4px); }
.po-card { width: min(560px, calc(100vw - 32px)); background: var(--theme-bg-base);
  border: 1px solid var(--theme-border-subtle); border-radius: 8px; box-shadow: var(--shadow-2xl); overflow: hidden; }
.po-head { display: flex; align-items: center; gap: 10px; padding: 12px 20px;
  border-bottom: 1px solid var(--theme-border-subtle); background: var(--theme-bg-overlay); color: var(--theme-text-secondary); }
.po-head h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--theme-text-primary); }
.po-body { padding: 16px 20px 20px; }
.explain { margin: 0 0 16px; line-height: 1.5; color: var(--theme-text-secondary); }
.track { height: 8px; border-radius: 4px; background: var(--theme-bg-hover); overflow: hidden; }
.fill { height: 100%; background: var(--accent-hover); transition: width .4s ease; }
.meta { display: flex; gap: 10px; align-items: baseline; margin-top: 10px; min-height: 1.4em; font-variant-numeric: tabular-nums; }
.current { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.actions { display: flex; justify-content: flex-end; margin-top: 16px; }
</style>
