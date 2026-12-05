<script setup lang="ts">
// Which way the forecast direction is off on average: ↻ clockwise (veered,
// to the right facing the wind), ↺ counter-clockwise (backed); nothing when
// the lean is too small to mean anything.
import { computed } from "vue";

import { TURN_LEFT, TURN_MIN_DEG, TURN_RIGHT } from "../config";
import { useText } from "../composables/useText";

const props = defineProps<{ turn: number | null }>();
const { t } = useText();
const deg = computed(() => Math.round(Math.abs(props.turn ?? 0)));
const right = computed(() => (props.turn ?? 0) > 0);
const shown = computed(() => props.turn !== null && Math.abs(props.turn) >= TURN_MIN_DEG);
</script>

<template>
  <span v-if="shown" class="turn" :title="t(right ? 'ranking.turnRight' : 'ranking.turnLeft', { deg })">
    {{ right ? TURN_RIGHT : TURN_LEFT }} {{ deg }}°
  </span>
</template>
