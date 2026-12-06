<script setup lang="ts">
// A tab of the about page written as headed parts (the overview, the
// scientific view): an intro, then per part a heading, a text and, where
// the part has items, a list of them. Texts under <base>.intro and
// <base>.<part>.title/.text/.items.<item>.title/.text; the numbers in them
// come from `params`.
import type { AboutPart } from "../config";
import { useText } from "../composables/useText";

defineProps<{ base: string; parts: AboutPart[]; params: Record<string, string | number> }>();
const { t } = useText();
</script>

<template>
  <div>
    <p>{{ t(`${base}.intro`, params) }}</p>
    <template v-for="part in parts" :key="part.key">
      <h3>{{ t(`${base}.${part.key}.title`) }}</h3>
      <p>{{ t(`${base}.${part.key}.text`, params) }}</p>
      <ul v-if="part.items">
        <li v-for="item in part.items" :key="item">
          <strong>{{ t(`${base}.${part.key}.items.${item}.title`) }}:</strong>
          {{ t(`${base}.${part.key}.items.${item}.text`, params) }}
        </li>
      </ul>
    </template>
  </div>
</template>

<style scoped>
h3 { margin: 14px 0 6px; font-size: 14px; font-weight: 600; color: var(--theme-text-primary); }
p { margin: 0 0 8px; color: var(--theme-text-secondary); }
ul { margin: 0 0 8px; padding-left: 18px; list-style: disc; color: var(--theme-text-secondary); }
li { margin-bottom: 6px; }
strong { color: var(--theme-text-primary); font-weight: 600; }
</style>
