// The local-situation explanation by SR.Intelligence: asked on request for
// the current selection, never twice for the same one, dropped when the
// station changes. While it is written, the steps advance by time (the
// server answers in one go).

import { computed, ref, watch } from "vue";

import { ApiError, postExplain } from "../api/client";
import { CHAT_FAILED, EXPLAIN_STEPS, EXPLAIN_TICK_MS } from "../config";
import { useCatalogue } from "./useCatalogue";
import { useSelection } from "./useSelection";

const busy = ref(false);
const explanation = ref<string | null>(null);
// An error code (explain.errors.<code>), or null.
const errorCode = ref<string | null>(null);
// The selection the explanation on screen was written for.
const explainedKey = ref<string | null>(null);
const startedAt = ref(0);
const now = ref(Date.now());
// Bumped whenever the station changes, so a late answer is dropped.
let generation = 0;
let ticker: number | null = null;

function tick(): void {
  now.value = Date.now();
}

export function useExplain(lang: () => string) {
  const selection = useSelection();
  const { chatAvailable } = useCatalogue();

  const key = computed(() => [selection.stationId.value, selection.variable.value, selection.days.value,
    selection.bucket.value, lang()].join("|"));
  // The explanation on screen is for exactly the current selection.
  const alreadyExplained = computed(() => explanation.value !== null && explainedKey.value === key.value);
  const canAsk = computed(() => !busy.value && chatAvailable.value && !alreadyExplained.value);
  const step = computed(() => {
    // The step to show for the time since the request started.
    const elapsed = now.value - startedAt.value;
    let index = 0;
    EXPLAIN_STEPS.forEach((s, i) => {
      if (elapsed >= s.atMs) index = i;
    });
    return index;
  });

  async function ask(): Promise<void> {
    if (!canAsk.value) return;
    const asked = key.value;
    const mine = generation;
    busy.value = true;
    errorCode.value = null;
    startedAt.value = Date.now();
    tick();
    ticker = window.setInterval(tick, EXPLAIN_TICK_MS);
    try {
      const body = await postExplain({ station: selection.stationId.value, days: selection.days.value,
        bucket: selection.bucket.value, var: selection.variable.value, lang: lang() });
      if (mine !== generation) return;
      explanation.value = body.explanation;
      explainedKey.value = asked;
    } catch (err) {
      if (mine === generation) errorCode.value = err instanceof ApiError ? err.code : CHAT_FAILED;
    } finally {
      if (mine === generation) stop();
    }
  }

  return { busy, explanation, errorCode, alreadyExplained, canAsk, step, ask };
}

function stop(): void {
  busy.value = false;
  if (ticker !== null) window.clearInterval(ticker);
  ticker = null;
}

export function installExplain(): void {
  // A new station: its own explanation, on request.
  watch(useSelection().stationId, () => {
    generation += 1;
    stop();
    explanation.value = null;
    explainedKey.value = null;
    errorCode.value = null;
  });
}
