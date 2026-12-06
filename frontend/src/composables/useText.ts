// Texts in the page language, with English and then a given text as fallbacks,
// and the small phrases built from codes (kinds, regions, coordinates). The
// page has one i18n instance (i18n.ts), so the helpers work on it directly.

import { computed } from "vue";

import { COORD_DECIMALS, DEFAULT_LANGUAGE } from "../config";
import { i18n } from "../i18n";

type Params = Record<string, string | number>;

const texts = i18n.global;
const t = texts.t as (key: string, params?: Params) => string;
const countryNames = computed(() => new Intl.DisplayNames([texts.locale.value], { type: "region" }));

function has(key: string): boolean {
  return texts.te(key) || texts.te(key, DEFAULT_LANGUAGE);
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
  return `${Math.abs(lat).toFixed(COORD_DECIMALS)}° ${ns}, ${Math.abs(lon).toFixed(COORD_DECIMALS)}° ${ew}`;
}

function countryName(code: string): string {
  // The browser writes the name out in the page language; an unknown code stays as it is.
  if (!code) return "";
  try {
    return countryNames.value.of(code) ?? code;
  } catch {
    return code;
  }
}

export function useText() {
  return { t, tOr, locale: texts.locale, kindText, regionText, varText, hemi, coordText, countryName };
}
