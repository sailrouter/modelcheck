import { describe, expect, it } from "vitest";

import type { VariableDef } from "../api/client";
import { agoText, fmt, hourOfDay, signedValue, skillText, timeLabel, utcText, valueText, withUnit } from "./format";

const WAVES: VariableDef = { id: "wave_height", label: "Wave height", unit: "m", kind: "scalar", decimals: 1, from_zero: true };
const TEMP: VariableDef = { id: "temperature", label: "Air", unit: "°C", kind: "scalar", decimals: 1, from_zero: false };

describe("format", () => {
  it("puts a space before units except degrees", () => {
    expect(withUnit("12", "kn")).toBe("12 kn");
    expect(withUnit("75", "°")).toBe("75°");
    expect(valueText(21.34, TEMP)).toBe("21.3°C");
  });

  it("says how long ago, in the page language", () => {
    const now = 1_000_000;
    expect(agoText(now - 10, now, "en")).toBe("now");
    expect(agoText(now - 5 * 60, now, "en")).toBe("5 minutes ago");
    expect(agoText(now - 3 * 3600, now, "en")).toBe("3 hours ago");
    expect(agoText(now - 86400, now, "en")).toBe("yesterday");
    expect(agoText(now - 2 * 3600, now, "de")).toBe("vor 2 Stunden");
  });

  it("writes a dash for no number", () => {
    expect(fmt(null, "kn")).toBe("–");
    expect(valueText(undefined, WAVES)).toBe("–");
    expect(skillText(null)).toBe("–");
  });

  it("signs positive errors and skill", () => {
    expect(signedValue(0.25, WAVES)).toBe("+0.3 m");
    expect(signedValue(-0.25, WAVES)).toBe("-0.3 m");
    expect(skillText(0.48)).toBe("+48 %");
    expect(skillText(-0.2)).toBe("-20 %");
  });

  it("writes times in UTC", () => {
    const t = Date.UTC(2026, 11, 5, 14, 0) / 1000;
    expect(utcText(t)).toBe("12-05 14:00 UTC");
    expect(timeLabel(t, 3600 * 6)).toBe("12-05 14h");
    expect(timeLabel(t, 86400)).toBe("12-05");
    expect(hourOfDay(6)).toBe("06:00");
  });
});
