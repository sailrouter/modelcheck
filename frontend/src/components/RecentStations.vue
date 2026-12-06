<script setup lang="ts">
// "Recently viewed": the stations anyone opened last (server /recent), with
// how long ago. Asked again every RECENT_POLL_MS while the tab is shown (at
// once when it is shown again) and whenever a station has been opened here;
// a click opens that station.
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";

import { fetchRecent, type RecentStation } from "../api/client";
import { MS_PER_S, RECENT_POLL_MS } from "../config";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";
import { agoText } from "../utils/format";

const { t, locale } = useText();
const selection = useSelection();
const recent = shallowRef<RecentStation[]>([]);
// When the list was read (UNIX s): the "… ago" texts count from it.
const readAt = ref(0);
let timer: number | null = null;

async function refresh(): Promise<void> {
  try {
    recent.value = (await fetchRecent()).stations;
    readAt.value = Math.floor(Date.now() / MS_PER_S);
  } catch {
    // Keep the list we have; the next turn asks again.
  }
}

// A hidden tab asks nothing: nobody reads the list there.
function refreshIfShown(): void {
  if (!document.hidden) void refresh();
}

onMounted(() => {
  void refresh();
  timer = window.setInterval(refreshIfShown, RECENT_POLL_MS);
  document.addEventListener("visibilitychange", refreshIfShown);
});
onBeforeUnmount(() => {
  if (timer !== null) window.clearInterval(timer);
  document.removeEventListener("visibilitychange", refreshIfShown);
});
// The station's details arrive after the server has marked it viewed.
watch(() => selection.station.value?.id, refresh);
</script>

<template>
  <section>
    <h3 :title="t('sidebar.recentHint')">{{ t("sidebar.recent") }}</h3>
    <ul v-if="recent.length" class="recent">
      <li v-for="s in recent" :key="s.id">
        <button
          type="button" class="ghost" :aria-current="s.id === selection.stationId.value ? 'true' : undefined"
          @click="selection.selectStation(s.id, locale)"
        >
          <span class="name">{{ s.name }}</span>
          <span class="when">{{ agoText(s.viewed, readAt, locale) }}</span>
        </button>
      </li>
    </ul>
    <p v-else class="muted hint">{{ t("sidebar.recentEmpty") }}</p>
  </section>
</template>

<style scoped>
h3 { margin: 0 0 8px; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .025em;
  color: var(--theme-text-muted); }
.recent { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
.recent button { width: 100%; display: flex; justify-content: space-between; align-items: baseline; gap: 8px;
  padding: 4px 6px; text-align: left; font-weight: 400; }
.recent button[aria-current="true"] { background: var(--theme-bg-hover); color: var(--theme-text-primary); }
.name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--theme-text-primary); }
.when { flex: none; font-size: 12px; color: var(--theme-text-muted); }
.hint { margin: 0; font-size: 12px; }
</style>
