<script setup lang="ts">
// The station pane's second tab: the local situation, explained by
// SR.Intelligence on request (no free chat). The button stays off until the
// selection changes.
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
  <div class="explain-tab">
    <button
      type="button" class="btn-primary ask" :disabled="!explain.canAsk.value"
      :title="explain.alreadyExplained.value ? t('explain.sameData') : ''" @click="explain.ask"
    >{{ t("explain.button") }}</button>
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
      <RichText v-else-if="explain.explanation.value" :text="explain.explanation.value" />
      <p v-else-if="errorText" class="muted">{{ errorText }}</p>
      <p v-else class="muted">{{ hint }}</p>
    </div>
  </div>
</template>

<style scoped>
.explain-tab { flex: 1; display: flex; flex-direction: column; gap: 8px; min-height: 0; }
.ask { align-self: flex-start; }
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
</style>
