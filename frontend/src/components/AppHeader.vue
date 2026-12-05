<script setup lang="ts">
// The top bar (the app's TopNav): the download progress of a run sent to
// the background, language and theme. Everything else is in the settings
// pane on the left.
import { computed } from "vue";

import { LANGUAGE_NAMES, PERCENT } from "../config";
import { useStatus } from "../composables/useStatus";
import { useText } from "../composables/useText";
import { useTheme } from "../composables/useTheme";
import { setLanguage } from "../i18n";

const { t, tOr, locale } = useText();
const { status, dismissedRun } = useStatus();
const { isDark, toggleTheme } = useTheme();
// public/logo.svg, under the page's base path.
const LOGO = `${import.meta.env.BASE_URL}logo.svg`;

// The small bar shows a run sent to the background.
const background = computed(() => status.value !== null && status.value.busy
  && status.value.started_at === dismissedRun.value);
const progressPct = computed(() => (status.value?.total ? Math.round((PERCENT * status.value.done) / status.value.total) : 0));
const progressText = computed(() => {
  const s = status.value;
  if (!s) return "";
  const phase = tOr(`progress.phase.${s.phase}.title`, t("progress.loading"));
  return `${phase} · ${t("progress.count", { done: s.done, total: s.total })}${s.current ? ` · ${s.current}` : ""}`;
});

function onLanguage(event: Event): void {
  void setLanguage((event.target as HTMLSelectElement).value);
}
</script>

<template>
  <header>
    <div class="brand"><img :src="LOGO" alt="">SailRouter <span>{{ t("app.title") }}</span></div>
    <div v-if="background" class="progress" role="status" aria-live="polite">
      <div class="track"><div class="fill" :style="{ width: `${progressPct}%` }" /></div>
      <span class="text">{{ progressText }}</span>
    </div>
    <div class="header-end">
      <select :value="locale" :title="t('app.languageTitle')" :aria-label="t('app.languageTitle')" @change="onLanguage">
        <option v-for="(name, code) in LANGUAGE_NAMES" :key="code" :value="code">{{ name }}</option>
      </select>
      <button type="button" class="ghost" :aria-pressed="isDark" :title="t('app.themeTitle')" @click="toggleTheme">
        {{ isDark ? t("app.themeBright") : t("app.themeDark") }}
      </button>
    </div>
  </header>
</template>

<style scoped>
header {
  position: sticky; top: 0; z-index: 1500; display: flex; flex-wrap: wrap; align-items: center;
  gap: 8px 24px; padding: 8px 16px; background: var(--theme-bg-overlay);
  border-bottom: 1px solid var(--theme-border-subtle); box-shadow: var(--shadow-lg);
}
.brand { display: flex; align-items: center; gap: 8px; font-weight: 700; letter-spacing: .025em; flex-shrink: 0; }
.brand img { width: 24px; height: 24px; }
.brand span { color: var(--theme-text-secondary); font-weight: 600; letter-spacing: 0; }
.header-end { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.progress { display: flex; align-items: center; gap: 8px; color: var(--theme-text-muted);
  min-width: 220px; max-width: 420px; flex: 1; }
.track { flex: 0 0 120px; height: 6px; border-radius: 3px; background: var(--theme-bg-hover); overflow: hidden; }
.fill { height: 100%; background: var(--accent-hover); transition: width .4s ease; }
.text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
