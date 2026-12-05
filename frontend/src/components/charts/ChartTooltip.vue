<script setup lang="ts">
// The hover box of every chart: beside the pointer (flipped left near the
// right edge), kept inside the chart, with the column line if there is one.
import { nextTick, ref, watch } from "vue";

import { SCI_MARK_RADIUS_PX, TIP_OFFSET_PX } from "../../config";
import { useModels } from "../../composables/useModels";
import type { Tip } from "../../utils/tooltip";
import ModelSwatch from "../ModelSwatch.vue";

const props = defineProps<{ tip: Tip | null; width: number; height: number }>();
const { obsColor } = useModels();
const box = ref<HTMLElement | null>(null);
const left = ref(0);
const top = ref(0);

async function place(): Promise<void> {
  // Measured after drawing: the box's size depends on its text.
  await nextTick();
  const tip = props.tip;
  const el = box.value;
  if (!tip || !el) return;
  const [x, y] = tip.anchor;
  const flip = x + TIP_OFFSET_PX + el.offsetWidth > props.width;
  left.value = flip ? x - TIP_OFFSET_PX - el.offsetWidth : x + TIP_OFFSET_PX;
  top.value = Math.max(0, Math.min(y, props.height - el.offsetHeight));
}

watch(() => props.tip, place);
</script>

<template>
  <template v-if="tip">
    <!-- The ring round a picked point (scatter, Taylor diagram). -->
    <div
      v-if="tip.mark" class="mark"
      :style="{ left: `${tip.mark[0] - SCI_MARK_RADIUS_PX}px`, top: `${tip.mark[1] - SCI_MARK_RADIUS_PX}px`,
                width: `${2 * SCI_MARK_RADIUS_PX}px`, height: `${2 * SCI_MARK_RADIUS_PX}px` }"
    />
    <div
      v-if="tip.cursor" class="cursor"
      :style="{ left: `${tip.cursor.x}px`, top: `${tip.cursor.top}px`, height: `${tip.cursor.height}px` }"
    />
    <div ref="box" class="tip" :style="{ left: `${left}px`, top: `${top}px` }">
      <div v-if="tip.head" class="head">{{ tip.head }}</div>
      <div v-for="(row, i) in tip.rows" :key="i">
        <ModelSwatch v-if="row.model" :model="row.model" />
        <ModelSwatch v-else :color="obsColor" />
        {{ row.label }}
        <strong v-if="row.strong">{{ row.value }}</strong>
        <template v-else>{{ row.value }}</template>
        <span v-if="row.note" class="ci"> {{ row.note }}</span>
      </div>
      <div v-for="fact in tip.facts ?? []" :key="fact.label">{{ fact.label }} <strong>{{ fact.value }}</strong></div>
    </div>
  </template>
</template>

<style scoped>
.mark { position: absolute; border: 2px solid var(--theme-text-primary); border-radius: 50%; pointer-events: none; }
.cursor { position: absolute; width: 1px; background: var(--theme-text-secondary); opacity: .5; pointer-events: none; }
.tip {
  position: absolute; background: var(--theme-bg-overlay); border: 1px solid var(--theme-border-subtle);
  border-radius: 4px; padding: 6px 10px; line-height: 1.5; pointer-events: none; white-space: nowrap;
  box-shadow: var(--shadow-xl); z-index: 2; font-variant-numeric: tabular-nums;
}
.head { color: var(--theme-text-muted); font-family: var(--mono); margin-bottom: 2px; }
strong { color: var(--theme-text-primary); }
</style>
