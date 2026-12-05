// Texts in the page language, with English and then a given text as fallbacks,
// and the small phrases built from codes (kinds, regions, coordinates).

import { computed } from "vue";
import { useI18n } from "vue-i18n";

import { DEFAULT_LANGUAGE } from "../config";

type Params = Record<string, string | number>;

export function useText() {
  const { t, te, locale } = useI18n({ useScope: "global" });

  function has(key: string): boolean {
    return te(key) || te(key, DEFAULT_LANGUAGE);
  }

  function tOr(key: string, otherwise: string, params: Params = {}): string {
    // The text for `key`, else English, else `otherwise`.
    return has(key) ? t(key, params) : otherwise;
  }

  function kindText(kind: string): string {
    return tOr(`kind.${kind}`, kind);
  }

  function regionText(region: string): string {
    return tOr(`region.${region}`, region);
  }

  function varText(id: string, field: string): string {
    // A quantity's label, inline name or description (var.<id>.<field>).
    return tOr(`var.${id}.${field}`, id);
  }

  function hemi(value: number, plus: string, minus: string): string {
    // "45° N"; the letters follow the language (O for Ost, Ouest, Oeste …).
    return `${Math.abs(value)}° ${t(`hemi.${value >= 0 ? plus : minus}`)}`;
  }

  function coordText(lat: number, lon: number): string {
    // "45.218° N, 14.573° E" (letters in the page language).
    const ns = t(`hemi.${lat >= 0 ? "N" : "S"}`);
    const ew = t(`hemi.${lon >= 0 ? "E" : "W"}`);
    return `${Math.abs(lat).toFixed(3)}° ${ns}, ${Math.abs(lon).toFixed(3)}° ${ew}`;
  }

  const countryNames = computed(() => new Intl.DisplayNames([locale.value], { type: "region" }));

  function countryName(code: string): string {
    // The browser writes the name out in the page language; an unknown code stays as it is.
    if (!code) return "";
    try {
      return countryNames.value.of(code) ?? code;
    } catch {
      return code;
    }
  }

  return { t, tOr, locale, kindText, regionText, varText, hemi, coordText, countryName };
}
