<script setup lang="ts">
// How fast each model loses accuracy: the mean absolute error for forecasts
// made 0-24 h, 24-48 h … before the hour, with its 95 % interval. Hover
// shows a lead time's numbers, best first.
import { computed } from "vue";

import type { Scores } from "../../api/client";
import { ERRORBAR_CAP_PX, LEAD_SPREAD_PX, MODEL_LINE_PX, POINT_RADIUS_PX } from "../../config";
import { useModels } from "../../composables/useModels";
import { useSelection } from "../../composables/useSelection";
import { useText } from "../../composables/useText";
import { sciDecimals, withUnit } from "../../utils/format";
import { niceAxis } from "../../utils/scale";
import { type LeadPoint, leadPoints } from "../../utils/science";
import { column, frame, inFrame, px, ticks } from "../../utils/sciFrame";
import { polyline } from "../../utils/timeChart";
import type { Tip } from "../../utils/tooltip";
import SciFrame from "./SciFrame.vue";

const props = defineProps<{ scores: Scores | null; models: string[]; width: number; height: number }>();
const emit = defineEmits<{ hover: [tip: Tip | null] }>();
const { t } = useText();
const selection = useSelection();
const { colorFor, dashFor, labelFor } = useModels();

const fr = computed(() => frame(props.width, props.height));
const n = computed(() => props.scores?.buckets.length ?? 0);
const points = computed(() => props.models.map((id) => ({ id, points: props.scores ? leadPoints(props.scores, id) : [] })));
const axis = computed(() => {
  let hi = 0;
  for (const m of points.value) for (const p of m.points) hi = Math.max(hi, p.mae + p.ci);
  return niceAxis(0, hi || 1, true);
});
const yTicks = computed(() => ticks(fr.value, axis.value, true));
const xLabels = computed(() => (props.scores?.buckets ?? []).map((b, i) => ({ at: xOf(i, 0), label: `${b.lead_from_h}–${b.lead_to_h}` })));
// Models side by side within each bucket, so their error bars stay apart.
const step = computed(() => (props.models.length > 1 ? (2 * LEAD_SPREAD_PX) / (props.models.length - 1) : 0));
const unitTitle = computed(() => `${t("sci.maeAxis")} [${selection.unit.value}]`);

function xOf(i: number, offset: number): number {
  return fr.value.left + ((i + 0.5) / n.value) * fr.value.w + offset;
}

function offsetOf(k: number): number {
  return step.value ? -LEAD_SPREAD_PX + k * step.value : 0;
}

function yOf(value: number): number {
  return px(fr.value, axis.value, value, true);
}

function marks(lead: LeadPoint[], k: number) {
  // Each bucket's point and error bar for one model, in pixels.
  return lead.map((p) => ({ x: xOf(p.i, offsetOf(k)), y: yOf(p.mae), y0: yOf(p.mae - p.ci), y1: yOf(p.mae + p.ci) }));
}

function linePoints(lead: LeadPoint[], k: number): [number, number][] {
  return marks(lead, k).map((p): [number, number] => [p.x, p.y]);
}

function barPath(m: { x: number; y0: number; y1: number }): string {
  const c = ERRORBAR_CAP_PX;
  return `M${m.x} ${m.y0} V${m.y1} M${m.x - c} ${m.y0} H${m.x + c} M${m.x - c} ${m.y1} H${m.x + c}`;
}

function onPoint(x: number, y: number): void {
  const i = inFrame(fr.value, x, y) ? column(fr.value, x, n.value) : null;
  const bucket = i === null ? undefined : props.scores?.buckets[i];
  const v = selection.currentVar.value;
  if (i === null || !bucket || !v) {
    emit("hover", null);
    return;
  }
  const d = sciDecimals(v);
  const rows = points.value.flatMap((m) => m.points.filter((p) => p.i === i).map((p) => ({ id: m.id, p })))
    .sort((a, b) => a.p.mae - b.p.mae)
    .map(({ id, p }) => ({ model: id, label: labelFor(id), value: withUnit(p.mae.toFixed(d), selection.unit.value),
      strong: true, note: `± ${p.ci.toFixed(d)} · n = ${p.n}` }));
  const cx = xOf(i, 0);
  emit("hover", { head: t("sci.tip.lead", { from: bucket.lead_from_h, to: bucket.lead_to_h }), rows,
    cursor: { x: cx, top: fr.value.top, height: fr.value.h }, mark: null, anchor: [cx, fr.value.top] });
}
</script>

<template>
  <SciFrame
    :fr="fr" :y-ticks="yTicks" :x-labels="xLabels" :x-title="t('sci.leadAxis')" :y-title="unitTitle"
    :note="!scores || !models.length ? t('sci.noData') : ''" @point="onPoint" @leave="emit('hover', null)"
  >
    <g v-for="(m, k) in points" :key="m.id" :stroke="colorFor(m.id)" :fill="colorFor(m.id)">
      <polyline
        v-if="m.points.length > 1" :points="polyline(linePoints(m.points, k))" fill="none"
        :stroke-width="MODEL_LINE_PX" :stroke-dasharray="dashFor(m.id) || undefined" stroke-linejoin="round"
      />
      <template v-for="p in marks(m.points, k)" :key="p.x">
        <path :d="barPath(p)" fill="none" />
        <circle :cx="p.x" :cy="p.y" :r="POINT_RADIUS_PX" stroke="none" />
      </template>
    </g>
  </SciFrame>
</template>
