<script setup lang="ts">
// A model's colour: a square, or (scientific view) a short line, dashed where its line is.
import { computed } from "vue";

import { useModels } from "../composables/useModels";

const props = defineProps<{ model?: string; color?: string }>();
const { colorFor, dashFor } = useModels();
const color = computed(() => props.color ?? (props.model ? colorFor(props.model) : ""));
const dash = computed(() => (props.model ? dashFor(props.model) : ""));
</script>

<template>
  <svg v-if="dash" class="swatch-line" width="16" height="6" aria-hidden="true">
    <line x1="0" y1="3" x2="16" y2="3" :stroke="color" stroke-width="2" :stroke-dasharray="dash" />
  </svg>
  <span v-else class="swatch" :style="{ background: color }" aria-hidden="true" />
</template>
