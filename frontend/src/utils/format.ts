// Numbers and times as the page writes them.

import type { VariableDef } from "../api/client";
import {
  DAY_S, HOUR_S, ISO_HOUR, ISO_MINUTE, ISO_MONTH_DAY, ISO_MONTH_MINUTE, MINUTE_S, MS_PER_S, PERCENT, RECENT_NOW_S,
  SCI_MAX_DECIMALS,
} from "../config";

export function isMissing(value: number | null | undefined): value is null | undefined {
  return value === null || value === undefined;
}

export function withUnit(text: string, unit: string): string {
  // "12 kn", "1.5 m", but "75°" and "21.3°C".
  return unit.startsWith("°") ? `${text}${unit}` : `${text} ${unit}`;
}

export function fmt(value: number | null | undefined, unit: string): string {
  // One decimal and the unit, or a dash for no number.
  return isMissing(value) ? "–" : `${value.toFixed(1)} ${unit}`;
}

export function valueText(value: number | null | undefined, v: VariableDef): string {
  return isMissing(value) ? "–" : withUnit(value.toFixed(v.decimals), v.unit);
}

export function signed(text: string, value: number): string {
  // "+1.2" for a positive number; a negative one carries its own sign.
  return value > 0 ? `+${text}` : text;
}

export function signedValue(value: number, v: VariableDef): string {
  return signed(valueText(value, v), value);
}

export function sciDecimals(v: VariableDef): number {
  // One decimal more than the quantity's own, at most SCI_MAX_DECIMALS.
  return Math.min(v.decimals + 1, SCI_MAX_DECIMALS);
}

export function skillText(skill: number | null | undefined): string {
  // Skill against persistence: +48 % beats it, -20 % does worse.
  return isMissing(skill) ? "–" : `${signed(String(Math.round(skill * PERCENT)), skill)} %`;
}

export function isoMinute(time: number): string {
  // "2026-12-05 14:00" (UTC).
  return new Date(time * MS_PER_S).toISOString().slice(...ISO_MINUTE).replace("T", " ");
}

export function utcText(time: number): string {
  // "12-05 14:00 UTC": the tooltips' time.
  return `${new Date(time * MS_PER_S).toISOString().slice(...ISO_MONTH_MINUTE).replace("T", " ")} UTC`;
}

export function timeLabel(time: number, step: number): string {
  // A time axis label: the date, with the hour when lines are closer than a day.
  const iso = new Date(time * MS_PER_S).toISOString();
  const day = iso.slice(...ISO_MONTH_DAY);
  return step >= DAY_S ? day : `${day} ${iso.slice(...ISO_HOUR)}h`;
}

export function agoText(time: number, now: number, locale: string): string {
  // "now", "5 minutes ago", "3 hours ago", "yesterday" in the page language.
  const ago = Math.max(0, now - time);
  const words = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  if (ago < RECENT_NOW_S) return words.format(0, "second");
  if (ago < HOUR_S) return words.format(-Math.floor(ago / MINUTE_S), "minute");
  if (ago < DAY_S) return words.format(-Math.floor(ago / HOUR_S), "hour");
  return words.format(-Math.floor(ago / DAY_S), "day");
}

export function hourOfDay(hour: number): string {
  // "06:00"
  return `${String(hour).padStart(2, "0")}:00`;
}
