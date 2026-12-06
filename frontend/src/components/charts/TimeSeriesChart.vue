<script setup lang="ts">
// Measured values and each shown model's forecast over time. The wheel or a
// two-finger pinch zooms, dragging moves the window, a double click (or
// double tap) resets; hovering shows
// every value of the hour under the pointer, the models in `models` order
// (the ranking list's).
import { computed, ref, useId } from "vue";

import type { Series, SeriesPoint } from "../../api/client";
import {
  AXIS_FONT_PX, AXIS_TITLE_X_PX, CSS_AXIS_TEXT, CSS_GRID, CSS_TIME_GRID, DOT_RADIUS_MODEL_PX, DOT_RADIUS_OBS_PX,
  DRAG_MIN_PX, HOUR_S, HOVER_MATCH_S, MARGIN, MODEL_LINE_PX, OBS_LINE_PX, PINCH_MIN_PX, TICK_LABEL_GAP_PX,
  WHEEL_ZOOM_RATE,
} from "../../config";
import { useModels } from "../../composables/useModels";
import { useSelection } from "../../composables/useSelection";
import { useText } from "../../composables/useText";
import { useTheme } from "../../composables/useTheme";
import { timeLabel, utcText, valueText, withUnit } from "../../utils/format";
import { axisValues, stepDecimals, timeTickStep, timeTicks } from "../../utils/scale";
import {
  clampWindow, type Drawn, inPlot, linePoints, nearestPoint, polyline, scales, timeAt, viewRange, xOf, yOf,
} from "../../utils/timeChart";
import type { Tip, TipRow } from "../../utils/tooltip";

const props = defineProps<{ series: Series; models: string[]; width: number; height: number }>();
const emit = defineEmits<{ hover: [tip: Tip | null] }>();
const { t, varText } = useText();
const selection = useSelection();
const { colorFor, dashFor, labelFor, obsColor } = useModels();
const { cssColor } = useTheme();

const drawn = computed<Drawn>(() => ({ hidden: selection.hidden, wind: selection.isWind.value,
  direction: selection.isDirection.value, fromZero: selection.currentVar.value?.from_zero ?? false }));
const sc = computed(() => scales(props.series, selection.zoom.value, drawn.value, props.width, props.height));
const colors = computed(() => ({ grid: cssColor(CSS_GRID), time: cssColor(CSS_TIME_GRID), axis: cssColor(CSS_AXIS_TEXT) }));
const yTicks = computed(() => {
  const decimals = stepDecimals(sc.value.y.step);
  const unit = selection.currentVar.value?.unit ?? "";
  return axisValues(sc.value.y).map((v) => ({ y: yOf(sc.value, v), label: withUnit(v.toFixed(decimals), unit) }));
});
const xTicks = computed(() => {
  const step = timeTickStep(sc.value.span);
  return timeTicks(sc.value.since, sc.value.until, step).map((time) => ({ x: xOf(sc.value, time), label: timeLabel(time, step) }));
});
const lines = computed(() => {
  const out = Object.entries(props.series.models)
    .filter(([id]) => !selection.hidden.has(id))
    .map(([id, points]) => ({ id, color: colorFor(id), dash: dashFor(id), points: linePoints(points, sc.value, drawn.value.wind), obs: false }));
  out.push({ id: "", color: obsColor.value, dash: "", points: linePoints(props.series.observations, sc.value, drawn.value.wind), obs: true });
  return out;
});
// Scientific view: the value axis named with its unit, e.g. "Wind [kn]".
const axisTitle = computed(() => (selection.isSci.value && selection.currentVar.value
  ? `${varText(selection.currentVar.value.id, "label")} [${selection.currentVar.value.unit}]` : ""));
const axisTitleY = computed(() => MARGIN.top + sc.value.h / 2);

// --- Hover --------------------------------------------------------------------------
function measuredText(o: SeriesPoint): string {
  const v = selection.currentVar.value;
  if (!selection.isWind.value) return v ? valueText(o.v, v) : "";
  const dir = o.wdir === null || o.wdir === undefined ? "" : ` · ${Math.round(o.wdir)}°`;
  const gust = o.gust ? ` · ${t("chart.gust")} ${o.gust.toFixed(0)} kn` : "";
  return `${(o.wspd ?? 0).toFixed(0)} kn${dir}${gust}`;
}

function forecastText(p: SeriesPoint): string {
  const v = selection.currentVar.value;
  if (!selection.isWind.value) return v ? valueText(p.v, v) : "";
  const dir = p.wdir === null || p.wdir === undefined ? "" : ` · ${Math.round(p.wdir)}°`;
  return `${(p.wspd ?? 0).toFixed(1)} kn${dir}`;
}

function tipAt(x: number): Tip {
  const time = Math.round(timeAt(sc.value, x) / HOUR_S) * HOUR_S;
  const cx = xOf(sc.value, time);
  const obs = nearestPoint(props.series.observations, time, HOVER_MATCH_S);
  const rows: TipRow[] = [obs
    ? { model: null, label: t("chart.measured"), value: measuredText(obs), strong: true }
    : { model: null, label: t("chart.noMeasurement"), value: "", strong: false }];
  for (const id of props.models) {
    const p = props.series.models[id]?.find((q) => q.t === time);
    if (p) rows.push({ model: id, label: labelFor(id), value: forecastText(p), strong: true });
  }
  return { head: utcText(time), rows, cursor: { x: cx, top: MARGIN.top, height: sc.value.h },
    mark: null, anchor: [cx, MARGIN.top] };
}

// --- Zoom and drag --------------------------------------------------------------------
// While dragging: where it started and the window then.
const drag = ref<{ x: number; from: number; to: number; moved: boolean } | null>(null);
// Fingers (or pointers) on the chart: pointer id -> x in the box. Two of them pinch.
const pointers = new Map<number, number>();
// While pinching: the fingers' distance and the time between them at the start, and the window's span then.
const pinch = ref<{ dist: number; time: number; span: number } | null>(null);

function boxX(event: MouseEvent): number {
  return event.clientX - (event.currentTarget as HTMLElement).getBoundingClientRect().left;
}

function fingerPair(): [number, number] | null {
  const [a, b] = [...pointers.values()];
  return a === undefined || b === undefined ? null : [a, b];
}

function startPinch(): void {
  const pair = fingerPair();
  if (!pair) return;
  const view = viewRange(props.series, selection.zoom.value);
  drag.value = null;
  emit("hover", null);
  pinch.value = { dist: Math.max(Math.abs(pair[0] - pair[1]), PINCH_MIN_PX), time: timeAt(sc.value, (pair[0] + pair[1]) / 2),
    span: view.to - view.from };
}

function movePinch(): void {
  // Fingers apart: a shorter window; the time that was between them stays between them.
  const p = pinch.value;
  const pair = fingerPair();
  if (!p || !pair) return;
  const span = (p.span * p.dist) / Math.max(Math.abs(pair[0] - pair[1]), PINCH_MIN_PX);
  const from = p.time - (((pair[0] + pair[1]) / 2 - MARGIN.left) / sc.value.w) * span;
  selection.zoom.value = clampWindow(props.series, from, from + span);
}

function onWheel(event: WheelEvent): void {
  const x = boxX(event);
  if (!inPlot(sc.value, x)) return;
  event.preventDefault();  // zoom the chart, not scroll the page
  const view = viewRange(props.series, selection.zoom.value);
  const time = timeAt(sc.value, x);
  const factor = Math.exp(event.deltaY * WHEEL_ZOOM_RATE);
  selection.zoom.value = clampWindow(props.series, time - (time - view.from) * factor, time + (view.to - time) * factor);
  emit("hover", tipAt(x));
}

function onDown(event: PointerEvent): void {
  const x = boxX(event);
  if (!inPlot(sc.value, x)) return;
  pointers.set(event.pointerId, x);
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
  if (pointers.size === 2) {
    startPinch();
    return;
  }
  const view = viewRange(props.series, selection.zoom.value);
  drag.value = { x, from: view.from, to: view.to, moved: false };
}

function onMove(event: PointerEvent): void {
  const x = boxX(event);
  if (pointers.has(event.pointerId)) pointers.set(event.pointerId, x);
  if (pinch.value) {
    movePinch();
    return;
  }
  const d = drag.value;
  if (d && (d.moved || Math.abs(x - d.x) >= DRAG_MIN_PX)) {
    d.moved = true;
    emit("hover", null);
    // Dragging right shows earlier hours.
    const dt = ((x - d.x) / sc.value.w) * (d.to - d.from);
    selection.zoom.value = clampWindow(props.series, d.from - dt, d.to - dt);
  } else if (!d) {
    emit("hover", inPlot(sc.value, x) ? tipAt(x) : null);
  }
}

function onUp(event: PointerEvent): void {
  // A finger lifted (or the browser took over to scroll the page): a pinch ends without a jump.
  pointers.delete(event.pointerId);
  if (pinch.value && pointers.size < 2) pinch.value = null;
  drag.value = null;
  const box = event.currentTarget as HTMLElement;
  if (box.hasPointerCapture(event.pointerId)) box.releasePointerCapture(event.pointerId);
}

function onLeave(): void {
  if (!drag.value) emit("hover", null);
}

function onReset(): void {
  selection.zoom.value = null;
}

// Unique per chart on the page (Vue's own id), so two clip paths never clash.
const clipId = `plot-clip-${useId()}`;
</script>

<template>
  <svg
    class="chart" :class="{ dragging: drag?.moved }" :viewBox="`0 0 ${width} ${height}`" role="img"
    :aria-label="t('chart.aria')" @wheel="onWheel" @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp"
    @pointercancel="onUp" @pointerleave="onLeave" @dblclick="onReset"
  >
    <defs><clipPath :id="clipId"><rect :x="MARGIN.left" :y="MARGIN.top" :width="sc.w" :height="sc.h" /></clipPath></defs>
    <g :font-size="AXIS_FONT_PX" :fill="colors.axis">
      <template v-for="tick in yTicks" :key="`y${tick.y}`">
        <line :x1="MARGIN.left" :x2="width - MARGIN.right" :y1="tick.y" :y2="tick.y" :stroke="colors.grid" />
        <text :x="MARGIN.left - TICK_LABEL_GAP_PX" :y="tick.y" text-anchor="end" dominant-baseline="middle">{{ tick.label }}</text>
      </template>
      <template v-for="tick in xTicks" :key="`x${tick.x}`">
        <line :x1="tick.x" :x2="tick.x" :y1="MARGIN.top" :y2="height - MARGIN.bottom" :stroke="colors.time" />
        <text :x="tick.x" :y="height - TICK_LABEL_GAP_PX" text-anchor="middle">{{ tick.label }}</text>
      </template>
      <text
        v-if="axisTitle" :x="AXIS_TITLE_X_PX" :y="axisTitleY" text-anchor="middle"
        :transform="`rotate(-90 ${AXIS_TITLE_X_PX} ${axisTitleY})`"
      >{{ axisTitle }}</text>
    </g>
    <!-- Clipped to the plot, so a zoomed window does not spill over the axes. -->
    <g :clip-path="`url(#${clipId})`">
      <template v-for="line in lines" :key="line.id">
        <template v-if="drawn.direction">
          <circle
            v-for="(p, i) in line.points" :key="i" :cx="p[0]" :cy="p[1]" :fill="line.color"
            :r="line.obs ? DOT_RADIUS_OBS_PX : DOT_RADIUS_MODEL_PX"
          />
        </template>
        <polyline
          v-else-if="line.points.length > 1" :points="polyline(line.points)" fill="none" :stroke="line.color"
          :stroke-width="line.obs ? OBS_LINE_PX : MODEL_LINE_PX" :stroke-dasharray="line.dash || undefined"
          stroke-linejoin="round"
        />
      </template>
    </g>
  </svg>
</template>

<style scoped>
/* pan-y: on a touch screen a vertical swipe still scrolls the page; a sideways swipe moves the window and a
   pinch zooms (both handled here, not by the browser). */
.chart { width: 100%; height: 100%; display: block; overflow: visible; cursor: grab; user-select: none; touch-action: pan-y; }
.chart.dragging { cursor: grabbing; }
</style>
