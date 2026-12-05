// The page's languages: English ships with the page, the others load when chosen.

import { createI18n } from "vue-i18n";

import { DEFAULT_LANGUAGE, LANG_STORAGE_KEY, LANGUAGE_NAMES } from "./config";
import en from "./locales/en.json";

type Messages = typeof en;

export const i18n = createI18n<[Messages], string, false>({
  legacy: false,
  locale: DEFAULT_LANGUAGE,
  fallbackLocale: DEFAULT_LANGUAGE,
  messages: { [DEFAULT_LANGUAGE]: en },
  // A missing text falls back to English without a console warning per key.
  missingWarn: false,
  fallbackWarn: false,
});

// The language files besides English, compiled at build time, each its own chunk.
const LOADERS = import.meta.glob<{ default: Messages }>(["./locales/*.json", "!./locales/en.json"]);

export function chooseLanguage(): string {
  // The one picked before, else the browser's first supported language.
  const saved = localStorage.getItem(LANG_STORAGE_KEY);
  if (saved && LANGUAGE_NAMES[saved]) return saved;
  for (const tag of navigator.languages.length ? navigator.languages : [navigator.language]) {
    const code = String(tag).slice(0, 2).toLowerCase();
    if (LANGUAGE_NAMES[code]) return code;
  }
  return DEFAULT_LANGUAGE;
}

export async function setLanguage(code: string): Promise<void> {
  // Loads the language once, then switches every text on the page.
  const lang = LANGUAGE_NAMES[code] ? code : DEFAULT_LANGUAGE;
  if (!i18n.global.availableLocales.includes(lang)) {
    const loader = LOADERS[`./locales/${lang}.json`];
    if (loader) i18n.global.setLocaleMessage(lang, (await loader()).default);
  }
  i18n.global.locale.value = lang;
  localStorage.setItem(LANG_STORAGE_KEY, lang);
  document.documentElement.lang = lang;
}
