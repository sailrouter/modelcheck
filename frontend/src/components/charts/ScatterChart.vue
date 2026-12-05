<script setup lang="ts">
// Every hour as a point: measured across, forecast up, the same scale on
// both axes so the dashed 1:1 line is the diagonal. Hover picks a point and
// lists that hour's measurement and every model's forecast.
import { computed } from "vue";

import type { Series } from "../../api/client";
import { SCATTER_OPACITY, SCATTER_RADIUS_PX } from "../../config";
import { useModels } from "../../composables/useModels";
import { useSelection } from "../../composables/useSelection";
import { useText } from "../../composables/useText";
import { signedValue, utcText, valueText } from "../../utils/format";
import { niceAxis } from "../../utils/scale";
import { measuredByHour, modelPairs } from "../../utils/science";
import { frame, inFrame, nearestPick, px, square, ticks } from "../../utils/sciFrame";
import type { Tip, TipRow } from "../../utils/tooltip";
import SciFrame from "./SciFrame.vue";

const props = defineProps<{ series: Series; models: string[]; width: number; height: number }>();
const emit = defineEmits<{ hover: [tip: Tip | null] }>();
const { t } = useText();
const selection = useSelection();
const { colorFor, labelFor, obsColor } = useModels();

const fr = computed(() => square(frame(props.width, props.height)));
const pairs = computed(() => {
  const measured = measuredByHour(props.series, selection.isWind.value);
  return props.models.map((id) => ({ id, pairs: modelPairs(props.series, id, measured, selection.isWind.value) }));
});
const axis = computed(() => {
  let lo = Infinity;
  let hi = -Infinity;
  for (const m of pairs.value) for (const p of m.pairs) {
    lo = Math.min(lo, p.f, p.o);
    hi = Math.max(hi, p.f, p.o);
  }
  return lo <= hi ? niceAxis(lo, hi, selection.currentVar.value?.from_zero ?? false) : null;
});
const dots = computed(() => {
  const a = axis.value;
  if (!a) return [];
  return pairs.value.flatMap((m) => m.pairs.map((p) => ({ id: m.id, ...p,
    x: px(fr.value, a, p.o, false), y: px(fr.value, a, p.f, true) })));
});
const unit = computed(() => selection.currentVar.value?.unit ?? "");
const note = computed(() => {
  if (selection.isDirection.value) return t("sci.notForDirection");
  return axis.value ? "" : t("sci.noData");
});
const diagonal = computed(() => {
  const a = axis.value;
  return a ? { x1: px(fr.value, a, a.min, false), y1: px(fr.value, a, a.min, true),
    x2: px(fr.value, a, a.max, false), y2: px(fr.value, a, a.max, true) } : null;
});

function onPoint(x: number, y: number): void {
  const pick = inFrame(fr.value, x, y) ? nearestPick(dots.value, x, y) : null;
  const v = selection.currentVar.value;
  if (!pick || !v) {
    emit("hover", null);
    return;
  }
  const rows: TipRow[] = [{ model: null, label: t("chart.measured"), value: valueText(pick.o, v), strong: true }];
  for (const d of dots.value) {
    if (d.t !== pick.t) continue;
    rows.push({ model: d.id, label: labelFor(d.id), value: valueText(d.f, v), strong: d === pick,
      note: `${t("sci.tip.error")} ${signedValue(d.f - d.o, v)}` });
  }
  emit("hover", { head: utcText(pick.t), rows, cursor: null, mark: [pick.x, pick.y], anchor: [pick.x, pick.y] });
}
</script>

<template>
  <SciFrame
    :fr="fr" :y-ticks="axis ? ticks(fr, axis, true) : []" :x-ticks="axis ? ticks(fr, axis, false) : []"
    :x-title="`${t('sci.measuredAxis')} [${unit}]`" :y-title="`${t('sci.forecastAxis')} [${unit}]`" :note="note"
    @point="onPoint" @leave="emit('hover', null)"
  >
    <!-- The 1:1 line: a forecast on it was exactly right. -->
    <line v-if="diagonal" v-bind="diagonal" :stroke="obsColor" stroke-dasharray="4 3" />
    <circle
      v-for="(d, i) in dots" :key="i" :cx="d.x" :cy="d.y" :r="SCATTER_RADIUS_PX" :fill="colorFor(d.id)"
      :fill-opacity="SCATTER_OPACITY"
    />
  </SciFrame>
</template>
