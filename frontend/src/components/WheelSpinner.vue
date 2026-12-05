<script setup lang="ts">
// Loading indicator: a turning steering wheel in the text colour.
import { WHEEL_SIZE_PX, WHEEL_SPIN_MS } from "../config";
import { useText } from "../composables/useText";

const { t } = useText();
</script>

<template>
  <svg
    class="wheel" :width="WHEEL_SIZE_PX" :height="WHEEL_SIZE_PX" viewBox="0 0 24 24" fill="none" role="img"
    :aria-label="t('app.loading')" :style="{ animation: `wheel-spin ${WHEEL_SPIN_MS}ms linear infinite` }"
  >
    <circle cx="12" cy="12" r="7" stroke="currentColor" stroke-width="1.6" />
    <g stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
      <line x1="12" y1="2.5" x2="12" y2="21.5" /><line x1="2.5" y1="12" x2="21.5" y2="12" />
      <line x1="5.3" y1="5.3" x2="18.7" y2="18.7" /><line x1="18.7" y1="5.3" x2="5.3" y2="18.7" />
    </g>
    <g fill="currentColor">
      <circle cx="12" cy="2.5" r="1.1" /><circle cx="12" cy="21.5" r="1.1" />
      <circle cx="2.5" cy="12" r="1.1" /><circle cx="21.5" cy="12" r="1.1" />
      <circle cx="5.3" cy="5.3" r="1.1" /><circle cx="18.7" cy="18.7" r="1.1" />
      <circle cx="18.7" cy="5.3" r="1.1" /><circle cx="5.3" cy="18.7" r="1.1" />
    </g>
    <circle cx="12" cy="12" r="1.8" fill="currentColor" />
  </svg>
</template>

<style scoped>
.wheel { display: block; color: var(--theme-text-secondary); }
</style>
