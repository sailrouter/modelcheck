<script setup lang="ts">
// SR.Intelligence's answer as paragraphs, lists and bold parts, drawn as
// elements (the text is never inserted as HTML).
import { computed } from "vue";

import { richBlocks } from "../utils/richText";

const props = defineProps<{ text: string }>();
const blocks = computed(() => richBlocks(props.text));
</script>

<template>
  <template v-for="(block, b) in blocks" :key="b">
    <ul v-if="block.list">
      <li v-for="(line, i) in block.lines" :key="i">
        <template v-for="(span, s) in line" :key="s"><strong v-if="span.bold">{{ span.text }}</strong><template v-else>{{ span.text }}</template></template>
      </li>
    </ul>
    <p v-else>
      <template v-for="(line, i) in block.lines" :key="i">
        <br v-if="i > 0"><template v-for="(span, s) in line" :key="s"><strong v-if="span.bold">{{ span.text }}</strong><template v-else>{{ span.text }}</template></template>
      </template>
    </p>
  </template>
</template>
