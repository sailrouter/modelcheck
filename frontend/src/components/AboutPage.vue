<script setup lang="ts">
// The about page: what Model check does, its data and credits, SailRouter,
// who makes it, and the licence.
import {
  AUTHOR, COPYRIGHT_YEAR, DATA_SOURCES, PAGE_MAIN, PRODUCT, PUBLISHER, SAILROUTER_HOST, SAILROUTER_URL, SOURCE_CODE_URL,
} from "../config";
import { usePage } from "../composables/usePage";
import { useText } from "../composables/useText";

const { t } = useText();
const { go } = usePage();
</script>

<template>
  <article class="about">
    <button type="button" class="btn-small back" @click="go(PAGE_MAIN)">← {{ t("about.back") }}</button>
    <h1>{{ t("about.title") }}</h1>

    <section class="card">
      <p>{{ t("about.intro") }}</p>
      <p>{{ t("about.views") }}</p>
      <p>{{ t("about.openSource") }} <a :href="SOURCE_CODE_URL" target="_blank" rel="noopener">{{ t("about.sourceLink") }}</a></p>
    </section>

    <section class="card">
      <h2 class="card-title">{{ t("about.sourcesTitle") }}</h2>
      <ul>
        <li v-for="s in DATA_SOURCES" :key="s.key">
          <a v-if="s.url" :href="s.url" target="_blank" rel="noopener"><strong>{{ s.name }}</strong></a>
          <strong v-else>{{ s.name }}</strong>: {{ t(`about.sources.${s.key}`) }}
        </li>
      </ul>
      <p>{{ t("about.intelligence") }}</p>
      <p class="warning">{{ t("about.notForecast") }}</p>
    </section>

    <section class="card">
      <h2 class="card-title">{{ PRODUCT }}</h2>
      <p>{{ t("about.sailrouter1") }}</p>
      <p>{{ t("about.sailrouter2") }}</p>
      <p><a :href="SAILROUTER_URL" target="_blank" rel="noopener">{{ SAILROUTER_HOST }}</a></p>
    </section>

    <section class="card">
      <h2 class="card-title">{{ t("about.authorTitle") }}</h2>
      <p>{{ t("about.author", { publisher: PUBLISHER, author: AUTHOR }) }}</p>
    </section>

    <section class="card">
      <h2 class="card-title">{{ t("about.licenceTitle") }}</h2>
      <p>{{ t("about.licence", { year: COPYRIGHT_YEAR, publisher: PUBLISHER }) }}</p>
    </section>
  </article>
</template>

<style scoped>
/* Full width (its scrollbar at the window's edge), the text in a column of at most 760 px in the middle. */
.about { padding: 16px max(16px, calc((100% - 760px) / 2)); display: flex; flex-direction: column; gap: 12px;
  line-height: 1.55; }
/* The page scrolls (App.vue: .about-scroll); its blocks keep their full height instead of shrinking to the window. */
.about > * { flex: none; }
.back { align-self: flex-start; }
h1 { margin: 4px 0; font-size: 20px; font-weight: 600; }
.card h2 { margin: 0 0 8px; }
p { margin: 0 0 8px; color: var(--theme-text-secondary); }
p:last-child { margin-bottom: 0; }
ul { margin: 0 0 8px; padding-left: 18px; list-style: disc; color: var(--theme-text-secondary); }
li { margin-bottom: 4px; }
strong { color: var(--theme-text-primary); font-weight: 600; }
a { color: var(--accent-hover); }
.warning { color: var(--theme-text-primary); font-weight: 500; }
</style>
