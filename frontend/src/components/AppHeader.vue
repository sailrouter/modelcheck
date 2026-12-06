<script setup lang="ts">
// The top bar (the app's TopNav): the logo (a link to sailrouter.ai),
// language and theme. Everything else is in the settings pane on the left.
import { LANGUAGE_NAMES, PRODUCT, SAILROUTER_URL } from "../config";
import { useText } from "../composables/useText";
import { useTheme } from "../composables/useTheme";
import { setLanguage } from "../i18n";

const { t, locale } = useText();
const { isDark, toggleTheme } = useTheme();
// public/logo.svg, under the page's base path.
const LOGO = `${import.meta.env.BASE_URL}logo.svg`;

function onLanguage(event: Event): void {
  void setLanguage((event.target as HTMLSelectElement).value);
}
</script>

<template>
  <header>
    <div class="brand">
      <a :href="SAILROUTER_URL" target="_blank" rel="noopener" :title="t('app.sailrouterTitle')"><img :src="LOGO" alt="">{{ PRODUCT }}</a>
      <span>{{ t("app.title") }}</span>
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
.brand a { display: flex; align-items: center; gap: 8px; color: inherit; text-decoration: none; }
.brand a:hover { color: var(--accent-hover); }
.brand img { width: 24px; height: 24px; }
.brand span { color: var(--theme-text-secondary); font-weight: 600; letter-spacing: 0; }
.header-end { margin-left: auto; display: flex; align-items: center; gap: 8px; }
</style>
