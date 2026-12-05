<script setup lang="ts">
// Search a station by code or name; the matches drop down like the app's menu.
import { computed, ref } from "vue";

import type { StationSummary } from "../api/client";
import { SEARCH_MAX_RESULTS, SEARCH_MIN_CHARS } from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";

const { t, locale, kindText, regionText } = useText();
const { stations } = useCatalogue();
const { selectStation } = useSelection();
const query = ref("");
const open = ref(false);

const matches = computed<StationSummary[]>(() => {
  // Code matches first (LDSP, 42058), then names containing the text.
  const q = query.value.trim().toLowerCase();
  if (q.length < SEARCH_MIN_CHARS) return [];
  const byCode: StationSummary[] = [];
  const byName: StationSummary[] = [];
  for (const s of stations.value) {
    if (s.id.toLowerCase().startsWith(q)) byCode.push(s);
    else if (s.name.toLowerCase().includes(q)) byName.push(s);
    if (byCode.length >= SEARCH_MAX_RESULTS) break;
  }
  return byCode.concat(byName).slice(0, SEARCH_MAX_RESULTS);
});

const placeholder = computed(() => t("header.searchPlaceholder", { count: stations.value.length.toLocaleString(locale.value) }));

function pick(id: string): void {
  query.value = "";
  open.value = false;
  void selectStation(id, locale.value);
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") query.value = "";
  const first = matches.value[0];
  if (event.key === "Enter" && first) pick(first.id);
}
</script>

<template>
  <div class="station-search">
    <input
      v-model="query" type="search" autocomplete="off" spellcheck="false" :placeholder="placeholder"
      :aria-label="t('header.searchAria')" @focus="open = true" @blur="open = false" @keydown="onKey"
    >
    <!-- pointerdown, not click: it fires before the field's blur closes the list. -->
    <div v-if="open && matches.length" class="results">
      <button v-for="s in matches" :key="s.id" type="button" @pointerdown.prevent="pick(s.id)">
        {{ s.name }} ({{ s.id }})<span class="muted"> · {{ kindText(s.kind) }} · {{ regionText(s.region) }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.station-search { position: relative; }
input { width: 100%; }
/* Wider than the pane: long names and their sea area fit on one line. */
.results {
  position: absolute; top: calc(100% + 4px); left: 0; width: 420px; max-width: calc(100vw - 32px); max-height: 60vh;
  overflow-y: auto;
  background: var(--theme-bg-overlay); border: 1px solid var(--theme-border-subtle); border-radius: 4px;
  box-shadow: var(--shadow-xl); z-index: 1600; padding: 4px 0;
}
.results button { display: block; width: 100%; text-align: left; border: 0; border-radius: 0;
  padding: 8px 12px; background: transparent; font-weight: 500; }
.results button:hover { background: var(--theme-bg-hover); }
</style>
