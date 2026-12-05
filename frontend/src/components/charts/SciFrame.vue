<script setup lang="ts">
// The analysis charts' frame: horizontal grid lines with their labels,
// optional vertical ones, the axis titles, and a note when there is no data.
// The chart itself goes into the slot; pointer moves are reported in pixels.
import { computed } from "vue";

import { AXIS_FONT_PX, CSS_AXIS_TEXT, CSS_GRID, SCI_AXIS_TITLE_PX, SCI_TICK_GAP_PX, TICK_LABEL_GAP_PX } from "../../config";
import { useTheme } from "../../composables/useTheme";
import type { Frame, Tick } from "../../utils/sciFrame";

const props = defineProps<{
  fr: Frame; yTicks?: Tick[]; xTicks?: Tick[]; xLabels?: Tick[]; xTitle?: string; yTitle?: string; note?: string;
}>();
const emit = defineEmits<{ point: [x: number, y: number]; leave: [] }>();
const { cssColor } = useTheme();
const colors = computed(() => ({ grid: cssColor(CSS_GRID), axis: cssColor(CSS_AXIS_TEXT) }));
const yMid = computed(() => props.fr.top + props.fr.h / 2);
const labelY = computed(() => props.fr.top + props.fr.h + SCI_TICK_GAP_PX);

function onMove(event: PointerEvent): void {
  const box = (event.currentTarget as SVGElement).getBoundingClientRect();
  emit("point", event.clientX - box.left, event.clientY - box.top);
}
</script>

<template>
  <svg
    class="chart" :viewBox="`0 0 ${fr.width} ${fr.height}`" role="img" :font-size="AXIS_FONT_PX"
    @pointermove="onMove" @pointerleave="emit('leave')"
  >
    <text v-if="note" :x="fr.width / 2" :y="fr.height / 2" :fill="colors.axis" text-anchor="middle">{{ note }}</text>
    <template v-else>
      <template v-for="tick in yTicks ?? []" :key="`y${tick.at}`">
        <line :x1="fr.left" :x2="fr.left + fr.w" :y1="tick.at" :y2="tick.at" :stroke="colors.grid" />
        <text :x="fr.left - TICK_LABEL_GAP_PX" :y="tick.at + 4" :fill="colors.axis" text-anchor="end">{{ tick.label }}</text>
      </template>
      <template v-for="tick in xTicks ?? []" :key="`x${tick.at}`">
        <line :x1="tick.at" :x2="tick.at" :y1="fr.top" :y2="fr.top + fr.h" :stroke="colors.grid" />
        <text :x="tick.at" :y="labelY" :fill="colors.axis" text-anchor="middle">{{ tick.label }}</text>
      </template>
      <text v-for="tick in xLabels ?? []" :key="`l${tick.at}`" :x="tick.at" :y="labelY" :fill="colors.axis" text-anchor="middle">
        {{ tick.label }}
      </text>
      <text v-if="xTitle" :x="fr.left + fr.w / 2" :y="fr.height - TICK_LABEL_GAP_PX" :fill="colors.axis" text-anchor="middle">
        {{ xTitle }}
      </text>
      <text
        v-if="yTitle" :x="SCI_AXIS_TITLE_PX" :y="yMid" :fill="colors.axis" text-anchor="middle"
        :transform="`rotate(-90 ${SCI_AXIS_TITLE_PX} ${yMid})`"
      >{{ yTitle }}</text>
      <slot />
    </template>
  </svg>
</template>

<style scoped>
.chart { width: 100%; height: 100%; display: block; overflow: visible; cursor: crosshair; }
</style>
