<script setup lang="ts">
// The about page as an overlay over the comparison (its own address, /about),
// one tab at a time: what Model check does, the scientific view explained,
// data and credits, the measurement networks, known limitations, the
// open-source project with its licence, and SailRouter with who makes it.
// The note that this is no navigation forecast stays below every tab.
// ✕, Esc or a click outside closes it.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import {
  ABOUT_LIMITS, ABOUT_NETWORKS, ABOUT_OPENSOURCE, ABOUT_OVERVIEW, ABOUT_SCIENCE, ABOUT_TABS, ABOUT_UNKNOWN, type AboutTab,
  AUTHOR, COPYRIGHT_YEAR, DATA_SOURCES, DIURNAL_MIN_VALUES, PAGE_MAIN, PERIOD_DAYS, PRODUCT, PUBLISHER, SAILROUTER_HOST,
  SAILROUTER_URL, SOURCE_CODE_URL,
} from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { usePage } from "../composables/usePage";
import { useText } from "../composables/useText";
import AboutParts from "./AboutParts.vue";

const { t, locale } = useText();
const { go } = usePage();
const { method, buckets } = useCatalogue();
const tab = ref<AboutTab>(ABOUT_TABS[0]);
// The scrolling text; another tab starts at its top.
const body = ref<HTMLElement | null>(null);
watch(tab, () => body.value?.scrollTo({ top: 0 }));
// The numbers the texts name, from the server's method and the page's config, so they always
// match what is computed; the periods as a list in the page language ("3, 7, 14 or 30").
const params = computed(() => ({
  periods: new Intl.ListFormat(locale.value, { type: "disjunction" }).format(PERIOD_DAYS.map(String)),
  leadDays: buckets.value.length || ABOUT_UNKNOWN,
  kn: method.value?.direction_min_kn ?? ABOUT_UNKNOWN,
  hours: method.value?.min_hours ?? ABOUT_UNKNOWN,
  delay: method.value?.delay_h ?? ABOUT_UNKNOWN,
  tol: method.value?.tolerance_min ?? ABOUT_UNKNOWN,
  pct: method.value?.ci_percent ?? ABOUT_UNKNOWN,
  paired: method.value?.paired_hours ?? ABOUT_UNKNOWN,
  rho: method.value?.autocorr_max ?? ABOUT_UNKNOWN,
  minValues: DIURNAL_MIN_VALUES,
  year: COPYRIGHT_YEAR,
  publisher: PUBLISHER,
}));

function close(): void {
  go(PAGE_MAIN);
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") close();
}

onMounted(() => document.addEventListener("keydown", onKey));
onBeforeUnmount(() => document.removeEventListener("keydown", onKey));
</script>

<template>
  <Teleport to="body">
    <div class="overlay" @click.self="close">
      <article class="card about" role="dialog" aria-modal="true" aria-labelledby="about-title">
        <div class="head">
          <h2 id="about-title">{{ t("about.title") }}</h2>
          <button type="button" class="ghost close" :title="t('method.close')" :aria-label="t('method.close')" @click="close">✕</button>
        </div>
        <div class="tabs about-tabs" role="tablist" :aria-label="t('about.tabsAria')">
          <button
            v-for="name in ABOUT_TABS" :key="name" type="button" role="tab" :aria-selected="name === tab"
            @click="tab = name"
          >{{ t(`about.tab.${name}`) }}</button>
        </div>

        <div ref="body" class="body">
          <div v-if="tab === 'overview'" role="tabpanel">
            <AboutParts base="about.overview" :parts="ABOUT_OVERVIEW" :params="params" />
            <p>{{ t("about.openSource") }} <a :href="SOURCE_CODE_URL" target="_blank" rel="noopener">{{ t("about.sourceLink") }}</a></p>
          </div>

          <AboutParts v-else-if="tab === 'science'" role="tabpanel" base="about.science" :parts="ABOUT_SCIENCE" :params="params" />

          <div v-else-if="tab === 'sources'" role="tabpanel">
            <ul>
              <li v-for="s in DATA_SOURCES" :key="s.key">
                <a v-if="s.url" :href="s.url" target="_blank" rel="noopener"><strong>{{ s.name }}</strong></a>
                <strong v-else>{{ s.name }}</strong>: {{ t(`about.sources.${s.key}`) }}
              </li>
            </ul>
            <p>{{ t("about.intelligence") }}</p>
          </div>

          <div v-else-if="tab === 'networks'" role="tabpanel">
            <p>{{ t("about.networksIntro") }}</p>
            <p v-for="n in ABOUT_NETWORKS" :key="n.key"><strong>{{ n.name }}:</strong> {{ t(`about.networks.${n.key}`) }}</p>
          </div>

          <div v-else-if="tab === 'limits'" role="tabpanel">
            <p>{{ t("about.limitsIntro") }}</p>
            <ul>
              <li v-for="key in ABOUT_LIMITS" :key="key">
                <strong>{{ t(`about.limits.${key}.title`) }}:</strong> {{ t(`about.limits.${key}.text`, params) }}
              </li>
            </ul>
          </div>

          <div v-else-if="tab === 'opensource'" role="tabpanel">
            <p class="repo"><a :href="SOURCE_CODE_URL" target="_blank" rel="noopener">{{ t("about.sourceLink") }}: {{ SOURCE_CODE_URL }}</a></p>
            <AboutParts base="about.opensource" :parts="ABOUT_OPENSOURCE" :params="params" />
          </div>

          <div v-else role="tabpanel">
            <h3>{{ PRODUCT }}</h3>
            <p>{{ t("about.sailrouter1") }}</p>
            <p>{{ t("about.sailrouter2") }}</p>
            <p><a :href="SAILROUTER_URL" target="_blank" rel="noopener">{{ SAILROUTER_HOST }}</a></p>
            <h3>{{ t("about.authorTitle") }}</h3>
            <p>{{ t("about.author", { publisher: PUBLISHER, author: AUTHOR }) }}</p>
          </div>
        </div>

        <p class="warning">{{ t("about.notForecast") }}</p>
      </article>
    </div>
  </Teleport>
</template>

<style scoped>
/* Over everything, the header included (z-index 1500). */
.overlay { position: fixed; inset: 0; z-index: 2000; display: flex; align-items: center; justify-content: center;
  background: rgb(0 0 0 / .5); backdrop-filter: blur(2px); padding: 16px; }
/* The same size for every tab, so switching tabs never moves it: 1100 px wide (enough for all seven tabs on
   one line in every language, the longest about 930 px) and 860 px high, both smaller on a smaller window.
   Title, tabs and the note stay put; only the tab's text scrolls. */
.about { width: min(1100px, 100%); height: min(860px, calc(100vh - 32px)); display: flex; flex-direction: column;
  box-shadow: var(--shadow-2xl); padding: 16px 20px; line-height: 1.55; }
.head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 8px; }
h2 { margin: 0; font-size: 18px; font-weight: 600; color: var(--theme-text-primary); }
.close { padding: 2px 8px; font-size: 16px; }
/* On a narrow screen the tabs wrap to a second line instead of overflowing. */
.about-tabs { flex: none; flex-wrap: wrap; margin-bottom: 12px; }
/* The scrollbar's room is kept on short tabs too, so the text never changes width between tabs. */
.body { flex: 1; min-height: 0; overflow-y: auto; scrollbar-gutter: stable; padding-right: 4px; }
h3 { margin: 14px 0 6px; font-size: 14px; font-weight: 600; color: var(--theme-text-primary); }
h3:first-child { margin-top: 0; }
p { margin: 0 0 8px; color: var(--theme-text-secondary); }
ul { margin: 0 0 8px; padding-left: 18px; list-style: disc; color: var(--theme-text-secondary); }
li { margin-bottom: 4px; }
strong { color: var(--theme-text-primary); font-weight: 600; }
a { color: var(--accent-hover); }
.repo a { font-weight: 600; }
.warning { flex: none; margin: 12px 0 0; padding-top: 10px; border-top: 1px solid var(--theme-border-subtle);
  color: var(--theme-text-primary); font-weight: 500; }
</style>
