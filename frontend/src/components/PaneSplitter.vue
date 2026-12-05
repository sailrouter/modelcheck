<script setup lang="ts">
// A drag handle between two panes (the app's resize grip): drag it, or use
// the arrow keys. Emits how many pixels the first pane should grow.
import { ref } from "vue";

import { SPLIT_KEY_STEP_PX } from "../config";

const props = defineProps<{ vertical?: boolean }>();
const emit = defineEmits<{ resize: [delta: number] }>();

// Pointer position at the last move while dragging, else null.
const last = ref<number | null>(null);

function position(event: PointerEvent): number {
  return props.vertical ? event.clientX : event.clientY;
}

function onDown(event: PointerEvent): void {
  last.value = position(event);
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
}

function onMove(event: PointerEvent): void {
  if (last.value === null) return;
  const now = position(event);
  emit("resize", now - last.value);
  last.value = now;
}

function onUp(event: PointerEvent): void {
  if (last.value === null) return;
  last.value = null;
  (event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId);
}

function onKey(event: KeyboardEvent): void {
  const grow = props.vertical ? "ArrowRight" : "ArrowDown";
  const shrink = props.vertical ? "ArrowLeft" : "ArrowUp";
  if (event.key !== grow && event.key !== shrink) return;
  event.preventDefault();
  emit("resize", event.key === grow ? SPLIT_KEY_STEP_PX : -SPLIT_KEY_STEP_PX);
}
</script>

<template>
  <div
    class="splitter" :class="{ vertical, dragging: last !== null }" role="separator"
    :aria-orientation="vertical ? 'vertical' : 'horizontal'" tabindex="0"
    @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp" @pointercancel="onUp" @keydown="onKey"
  />
</template>

<style scoped>
.splitter { flex: none; height: 12px; cursor: row-resize; touch-action: none; position: relative; }
.splitter::after { content: ""; position: absolute; left: 50%; top: 4px; width: 40px; height: 4px;
  margin-left: -20px; border-radius: 9999px; background: var(--theme-border-strong); }
.splitter.vertical { height: auto; cursor: col-resize; }
.splitter.vertical::after { left: 4px; top: 50%; width: 4px; height: 40px; margin: -20px 0 0; }
.splitter:hover::after, .splitter:focus-visible::after, .splitter.dragging::after { background: var(--accent-hover); }
.splitter:focus { outline: none; }
@media (max-width: 1000px) { .splitter { display: none; } }
</style>
