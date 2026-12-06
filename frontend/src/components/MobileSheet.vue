<script setup lang="ts">
// A sheet that slides up from the bottom of the phone layout (choosing a
// station, the settings). ✕, Esc or a tap outside closes it.
import { onBeforeUnmount, onMounted } from "vue";

import { useText } from "../composables/useText";

defineProps<{ title: string }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useText();

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") emit("close");
}

onMounted(() => document.addEventListener("keydown", onKey));
onBeforeUnmount(() => document.removeEventListener("keydown", onKey));
</script>

<template>
  <Teleport to="body">
    <div class="sheet-overlay" @click.self="emit('close')">
      <section class="sheet" role="dialog" aria-modal="true" :aria-label="title">
        <div class="head">
          <h2>{{ title }}</h2>
          <button type="button" class="ghost close" :title="t('method.close')" :aria-label="t('method.close')" @click="emit('close')">✕</button>
        </div>
        <!-- Outside the scrolling part, so a drop-down (the station search) is not cut off. -->
        <div v-if="$slots.top" class="top"><slot name="top" /></div>
        <div class="content"><slot /></div>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
/* Over the page and its header (z-index 1500), under the about overlay (2000). */
.sheet-overlay { position: fixed; inset: 0; z-index: 1800; display: flex; align-items: flex-end;
  background: rgb(0 0 0 / .5); }
.sheet { width: 100%; max-height: 85vh; display: flex; flex-direction: column; background: var(--theme-bg-base);
  border-top: 1px solid var(--theme-border-subtle); border-radius: 14px 14px 0 0; box-shadow: var(--shadow-2xl);
  animation: up .18s ease-out; }
@keyframes up { from { transform: translateY(30%); opacity: 0; } }
.head { display: flex; align-items: center; justify-content: space-between; padding: 12px 16px 8px; }
h2 { margin: 0; font-size: 16px; font-weight: 600; }
.close { padding: 4px 10px; font-size: 16px; }
.top { position: relative; z-index: 2; padding: 0 16px 12px; display: flex; flex-direction: column; gap: 8px; }
.content { overflow-y: auto; padding: 4px 16px 20px; display: flex; flex-direction: column; gap: 16px; }
</style>
