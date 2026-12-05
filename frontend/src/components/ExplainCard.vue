<script setup lang="ts">
// The local situation, explained by SR.Intelligence on request (no free
// chat). The button stays off until the selection changes.
import { computed } from "vue";

import { CHAT_FAILED, CHAT_UNAVAILABLE, EXPLAIN_DONE_MARK, EXPLAIN_STEPS } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useExplain } from "../composables/useExplain";
import { useText } from "../composables/useText";
import RichText from "./RichText.vue";
import WheelSpinner from "./WheelSpinner.vue";

const { t, tOr, locale } = useText();
const { chatAvailable } = useCatalogue();
const explain = useExplain(() => locale.value);

const errorText = computed(() => {
  const code = explain.errorCode.value;
  return code ? tOr(`explain.errors.${code}`, t(`explain.errors.${CHAT_FAILED}`)) : "";
});
const hint = computed(() => (chatAvailable.value ? t("explain.hint") : t(`explain.errors.${CHAT_UNAVAILABLE}`)));
</script>

<template>
  <section class="card explain-card">
    <div class="head">
      <h2 class="card-title">{{ t("explain.title") }}</h2>
      <button
        type="button" class="btn-primary" :disabled="!explain.canAsk.value"
        :title="explain.alreadyExplained.value ? t('explain.sameData') : ''" @click="explain.ask"
      >{{ t("explain.button") }}</button>
    </div>
    <div class="box">
      <!-- While writing: done ✓, the current step with the wheel, later ones muted. -->
      <ol v-if="explain.busy.value" class="steps">
        <li
          v-for="(s, i) in EXPLAIN_STEPS" :key="s.key"
          :class="i < explain.step.value ? 'done' : i > explain.step.value ? 'todo' : 'current'"
        >
          <span class="mark">
            <template v-if="i < explain.step.value">{{ EXPLAIN_DONE_MARK }}</template>
            <WheelSpinner v-else-if="i === explain.step.value" />
          </span>
          {{ t(`explain.steps.${s.key}`) }}<template v-if="i === explain.step.value">…</template>
        </li>
      </ol>
      <template v-else-if="explain.explanation.value">
        <RichText :text="explain.explanation.value" />
        <p class="ai-label">{{ t("station.aiLabel") }}</p>
      </template>
      <p v-else-if="errorText" class="muted">{{ errorText }}</p>
      <p v-else class="muted">{{ hint }}</p>
    </div>
  </section>
</template>

<style scoped>
.explain-card { flex: 1; display: flex; flex-direction: column; }
.head { display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding-bottom: 8px; margin-bottom: 8px; border-bottom: 1px solid var(--theme-border-subtle); }
.head h2 { margin: 0; }
.box { flex: 1; overflow-y: auto; line-height: 1.5; padding: 2px 4px 4px; min-height: 80px; }
.box :deep(p) { margin: 0 0 8px; }
.box :deep(ul) { margin: 0 0 8px; padding-left: 18px; list-style: disc; }
.steps { list-style: none; margin: 0; padding: 2px 0; display: flex; flex-direction: column; gap: 6px; }
.steps li { display: flex; align-items: center; gap: 8px; }
.mark { width: 20px; display: inline-flex; justify-content: center; flex: none; }
.done { color: var(--theme-text-secondary); }
.done .mark { color: var(--best); font-weight: 700; }
.current { color: var(--theme-text-primary); font-weight: 500; }
.todo { color: var(--theme-text-muted); }
@media (max-width: 1000px) { .explain-card { min-height: 240px; } }
</style>
