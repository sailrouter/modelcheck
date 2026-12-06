<script setup lang="ts">
// Correlation (angle) and spread relative to the measurement (distance from
// the corner) in one picture; the measurement sits at 1 on the axis and the
// dashed rings mark equal centred error round it. Hover picks a model.
import { computed, useId } from "vue";

import type { Series } from "../../api/client";
import {
  CORR_DECIMALS, CSS_AXIS_TEXT, CSS_GRID, FLOAT_EPSILON, SCI_TICK_GAP_PX, TAYLOR_CORR_LABEL, TAYLOR_EXTENT_MARGIN, TAYLOR_MIN_EXTENT, TAYLOR_POINT_RADIUS_PX,
  TAYLOR_R_TICKS, TAYLOR_RMS_RINGS, TICK_LABEL_GAP_PX,
} from "../../config";
import { useModels } from "../../composables/useModels";
import { useSelection } from "../../composables/useSelection";
import { useText } from "../../composables/useText";
import { useTheme } from "../../composables/useTheme";
import { niceStep, stepDecimals } from "../../utils/scale";
import { centredError, measuredByHour, modelPairs, taylorPoint } from "../../utils/science";
import { frame, nearestPick } from "../../utils/sciFrame";
import type { Tip } from "../../utils/tooltip";
import SciFrame from "./SciFrame.vue";

const props = defineProps<{ series: Series; models: string[]; width: number; height: number }>();
const emit = defineEmits<{ hover: [tip: Tip | null] }>();
const { t } = useText();
const selection = useSelection();
const { colorFor, labelFor, obsColor } = useModels();
const { cssColor } = useTheme();
const colors = computed(() => ({ grid: cssColor(CSS_GRID), axis: cssColor(CSS_AXIS_TEXT) }));

const fr = computed(() => frame(props.width, props.height));
const stats = computed(() => {
  const wind = selection.isWind.value;
  const measured = measuredByHour(props.series, wind);
  return props.models.flatMap((id) => {
    const point = taylorPoint(modelPairs(props.series, id, measured, wind));
    return point ? [{ id, ...point }] : [];
  });
});
const extent = computed(() => Math.max(TAYLOR_MIN_EXTENT, ...stats.value.map((p) => p.ratio * TAYLOR_EXTENT_MARGIN)));
// Origin at the bottom left; the quarter circle fills the plot.
const geo = computed(() => {
  const radius = Math.min(fr.value.w, fr.value.h);
  return { x0: fr.value.left, y0: fr.value.top + radius, radius };
});
const step = computed(() => niceStep(extent.value));

function xy(ratio: number, r: number): [number, number] {
  const angle = Math.acos(Math.max(0, Math.min(1, r)));
  const dist = (ratio / extent.value) * geo.value.radius;
  return [geo.value.x0 + dist * Math.cos(angle), geo.value.y0 - dist * Math.sin(angle)];
}

function radiusOf(value: number): number {
  return (value / extent.value) * geo.value.radius;
}

const arcs = computed(() => {
  const out: { rad: number; label: string }[] = [];
  for (let s = step.value; s <= extent.value + FLOAT_EPSILON; s += step.value) out.push({ rad: radiusOf(s), label: s.toFixed(stepDecimals(step.value)) });
  return out;
});
const spokes = computed(() => TAYLOR_R_TICKS.map((r) => ({ r, end: xy(extent.value, r) })));
const measuredAt = computed(() => xy(1, 1));
const dots = computed(() => stats.value.map((p) => {
  const [x, y] = xy(p.ratio, p.r);
  return { ...p, x, y };
}));
const note = computed(() => {
  if (selection.isDirection.value) return t("sci.notForDirection");
  return stats.value.length ? "" : t("sci.noData");
});
const clip = computed(() => {
  const g = geo.value;
  return `M${g.x0} ${g.y0} h${g.radius} A${g.radius} ${g.radius} 0 0 0 ${g.x0} ${g.y0 - g.radius} Z`;
});
// Unique per chart on the page (Vue's own id), so two clip paths never clash.
const clipId = `taylor-clip-${useId()}`;

function onPoint(x: number, y: number): void {
  const [mx, my] = measuredAt.value;
  const pick = nearestPick([...dots.value, { id: "", x: mx, y: my, ratio: 1, r: 1, n: 0 }], x, y);
  if (!pick) {
    emit("hover", null);
    return;
  }
  const base = { head: "", cursor: null, mark: [pick.x, pick.y] as [number, number], anchor: [pick.x, pick.y] as [number, number] };
  if (!pick.id) {
    emit("hover", { ...base, rows: [{ model: null, label: t("chart.measured"), value: "", strong: false }] });
    return;
  }
  const facts = [
    { label: t("sci.taylorCorrAxis"), value: pick.r.toFixed(CORR_DECIMALS) },
    { label: t("sci.taylorStdAxis"), value: pick.ratio.toFixed(2) },
    { label: t("sci.tip.crmsd"), value: centredError(pick).toFixed(2) },
  ];
  emit("hover", { ...base, rows: [{ model: pick.id, label: labelFor(pick.id), value: "", strong: false, note: `n = ${pick.n}` }], facts });
}
</script>

<template>
  <SciFrame :fr="fr" :note="note" @point="onPoint" @leave="emit('hover', null)">
    <defs><clipPath :id="clipId"><path :d="clip" /></clipPath></defs>
    <g fill="none" :stroke="colors.grid">
      <path v-for="a in arcs" :key="a.rad" :d="`M${geo.x0 + a.rad} ${geo.y0} A${a.rad} ${a.rad} 0 0 0 ${geo.x0} ${geo.y0 - a.rad}`" />
      <line v-for="s in spokes" :key="s.r" :x1="geo.x0" :y1="geo.y0" :x2="s.end[0]" :y2="s.end[1]" />
      <!-- Rings of equal centred error round the measurement (1, 0). -->
      <g :clip-path="`url(#${clipId})`" stroke-dasharray="3 3">
        <circle v-for="ring in TAYLOR_RMS_RINGS" :key="ring" :cx="measuredAt[0]" :cy="measuredAt[1]" :r="radiusOf(ring)" />
      </g>
    </g>
    <g :fill="colors.axis">
      <text v-for="a in arcs" :key="a.rad" :x="geo.x0 + a.rad" :y="geo.y0 + SCI_TICK_GAP_PX" text-anchor="middle">{{ a.label }}</text>
      <text v-for="s in spokes" :key="s.r" :x="s.end[0] + 4" :y="s.end[1] - 2">{{ s.r }}</text>
      <text :x="geo.x0 + geo.radius / 2" :y="fr.height - TICK_LABEL_GAP_PX" text-anchor="middle">{{ t("sci.taylorStdAxis") }}</text>
      <text :x="geo.x0 + geo.radius * TAYLOR_CORR_LABEL.x" :y="geo.y0 - geo.radius * TAYLOR_CORR_LABEL.y">{{ t("sci.taylorCorrAxis") }}</text>
    </g>
    <circle :cx="measuredAt[0]" :cy="measuredAt[1]" :r="TAYLOR_POINT_RADIUS_PX" :fill="obsColor" />
    <circle v-for="d in dots" :key="d.id" :cx="d.x" :cy="d.y" :r="TAYLOR_POINT_RADIUS_PX" :fill="colorFor(d.id)" />
  </SciFrame>
</template>
