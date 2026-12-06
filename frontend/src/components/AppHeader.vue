<script setup lang="ts">
// The top bar (the app's TopNav): the logo (a link to sailrouter.ai), a link
// to the about page, language and theme. Everything else is in the settings
// pane on the left.
import { APP_BRAND, LANGUAGE_NAMES, PAGE_ABOUT, PRODUCT, SAILROUTER_URL } from "../config";
import { usePage } from "../composables/usePage";
import { useText } from "../composables/useText";
import { useTheme } from "../composables/useTheme";
import { setLanguage } from "../i18n";

const { t, locale } = useText();
const { isDark, toggleTheme } = useTheme();
const { isAbout, go } = usePage();
const BASE_URL = import.meta.env.BASE_URL;
// public/logo.svg, under the page's base path.
const LOGO = `${BASE_URL}logo.svg`;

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
      <a
        class="learn" :href="`${BASE_URL}${PAGE_ABOUT}`" :aria-current="isAbout ? 'page' : undefined"
        @click.prevent="go(PAGE_ABOUT)"
      >{{ t("app.learnAbout", { name: APP_BRAND }) }}</a>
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
.learn { margin-right: 8px; color: var(--accent-hover); font-weight: 500; text-decoration: none; }
.learn:hover { text-decoration: underline; }
.learn[aria-current="page"] { color: var(--theme-text-primary); }
</style>
