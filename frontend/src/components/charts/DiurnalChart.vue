<script setup lang="ts">
// The mean error for each hour of the day in local solar time: a pattern
// points to the daily cycle (sea breeze, nights) being handled badly.
// Hover shows an hour's mean error per model.
import { computed } from "vue";

import type { Series } from "../../api/client";
import { DIURNAL_TICK_STEP_H, HOURS_PER_DAY, MODEL_LINE_PX } from "../../config";
import { useModels } from "../../composables/useModels";
import { useSelection } from "../../composables/useSelection";
import { useText } from "../../composables/useText";
import { hourOfDay, signedValue } from "../../utils/format";
import { niceAxis } from "../../utils/scale";
import { diurnalMeans, measuredByHour, modelPairs } from "../../utils/science";
import { column, frame, inFrame, px, ticks, type Tick } from "../../utils/sciFrame";
import { polyline } from "../../utils/timeChart";
import type { Tip, TipRow } from "../../utils/tooltip";
import SciFrame from "./SciFrame.vue";

const props = defineProps<{ series: Series; models: string[]; width: number; height: number }>();
const emit = defineEmits<{ hover: [tip: Tip | null] }>();
const { t } = useText();
const selection = useSelection();
const { colorFor, dashFor, labelFor, obsColor } = useModels();

const fr = computed(() => frame(props.width, props.height));
const means = computed(() => {
  const wind = selection.isWind.value;
  const measured = measuredByHour(props.series, wind);
  const lon = selection.station.value?.lon ?? 0;
  return props.models.map((id) => ({ id,
    means: diurnalMeans(modelPairs(props.series, id, measured, wind), lon, selection.isDirection.value) }));
});
const axis = computed(() => {
  let lim = 0;
  for (const m of means.value) for (const v of m.means) if (v !== null) lim = Math.max(lim, Math.abs(v));
  return lim ? niceAxis(-lim, lim, false) : null;
});
const xTicks = computed<Tick[]>(() => {
  const out: Tick[] = [];
  for (let h = 0; h <= HOURS_PER_DAY; h += DIURNAL_TICK_STEP_H) {
    out.push({ at: fr.value.left + (h / HOURS_PER_DAY) * fr.value.w, label: `${String(h % HOURS_PER_DAY).padStart(2, "0")}h` });
  }
  return out;
});
const zeroY = computed(() => (axis.value ? px(fr.value, axis.value, 0, true) : 0));

function xOf(hour: number): number {
  return fr.value.left + ((hour + 0.5) / HOURS_PER_DAY) * fr.value.w;
}

function linePoints(values: (number | null)[]): [number, number][] {
  const out: [number, number][] = [];
  const a = axis.value;
  if (!a) return out;
  values.forEach((v, h) => {
    if (v !== null) out.push([xOf(h), px(fr.value, a, v, true)]);
  });
  return out;
}

function onPoint(x: number, y: number): void {
  const hour = inFrame(fr.value, x, y) ? column(fr.value, x, HOURS_PER_DAY) : null;
  const v = selection.currentVar.value;
  if (hour === null || !v) {
    emit("hover", null);
    return;
  }
  const rows: TipRow[] = [];
  for (const m of means.value) {
    const mean = m.means[hour];
    if (mean !== null && mean !== undefined) rows.push({ model: m.id, label: labelFor(m.id), value: signedValue(mean, v), strong: true });
  }
  const head = t("sci.tip.hour", { from: hourOfDay(hour), to: hourOfDay((hour + 1) % HOURS_PER_DAY) });
  emit("hover", { head, rows, cursor: { x: xOf(hour), top: fr.value.top, height: fr.value.h }, mark: null,
    anchor: [xOf(hour), fr.value.top] });
}
</script>

<template>
  <SciFrame
    :fr="fr" :y-ticks="axis ? ticks(fr, axis, true) : []" :x-ticks="xTicks" :x-title="t('sci.solarHourAxis')"
    :y-title="`${t('sci.biasAxis')} [${selection.unit.value}]`" :note="axis ? '' : t('sci.noData')"
    @point="onPoint" @leave="emit('hover', null)"
  >
    <line :x1="fr.left" :x2="fr.left + fr.w" :y1="zeroY" :y2="zeroY" :stroke="obsColor" />
    <template v-for="m in means" :key="m.id">
      <polyline
        v-if="linePoints(m.means).length > 1" :points="polyline(linePoints(m.means))" fill="none" :stroke="colorFor(m.id)"
        :stroke-width="MODEL_LINE_PX" :stroke-dasharray="dashFor(m.id) || undefined" stroke-linejoin="round"
      />
    </template>
  </SciFrame>
</template>
