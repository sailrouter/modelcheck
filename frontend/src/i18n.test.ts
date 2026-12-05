import { describe, expect, it } from "vitest";

import { i18n } from "./i18n";

describe("texts", () => {
  it("finds keys with spaces (sea areas) and fills placeholders", () => {
    const { t, te } = i18n.global;
    expect(te("region.Black Sea")).toBe(true);
    expect(t("region.Black Sea")).toBe("Black Sea");
    expect(t("header.searchPlaceholder", { count: "1,362" })).toBe("Search 1,362 stations: name or code");
  });
});
