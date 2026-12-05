// @vitest-environment happy-dom
// The whole page against a fake API: it starts, opens a station, draws the
// list and every chart in both views. The map (WebGL) is left out.
import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import App from "./App.vue";
import { i18n } from "./i18n";

const H = 3600;
const T0 = 1795996800;
const SCI = { mae: 1.2, mae_ci: 0.3, bias: 0.4, bias_ci: 0.2, rmse: 1.5, r: 0.8, skill: 0.3, n_hours: 60 };
const ROW = { model: "om_a", label: "Model A", n_obs: 60, n_pairs: 60, status: "ok", rank: 1, mae_kn: 1.2, bias_kn: 0.4,
  dir_mae_deg: 12, dir_bias_deg: -5, sci: SCI };
const HOURS = Array.from({ length: 60 }, (_, i) => i);

const ANSWERS: Record<string, unknown> = {
  stations: {
    stations: [{ id: "LDRI", name: "Rijeka", lat: 45.2, lon: 14.6, kind: "airport", region: "Adriatic", source: "metar" }],
    tracked: ["LDRI"], lead_buckets_h: [[0, 24], [24, 48]], min_obs: 24, chat_available: true,
    variables: [{ id: "wind", label: "Wind", unit: "kn", kind: "scalar", decimals: 0, from_zero: true }],
    method: { tolerance_min: 10, roughness_m: 0.0002, target_height_m: 10, delay_h: 1, direction_min_kn: 5, min_hours: 24,
      obs_interval_min: 30, forecast_interval_h: 3, ci_percent: 95 },
  },
  station: {
    id: "LDRI", name: "Rijeka", lat: 45.2, lon: 14.6, note: "", curated: false, region: "Adriatic", source: "metar",
    kind: "airport", coast_km: 1.2, elevation_m: 80, country: "HR", operator: "", description: "By the sea.",
    height_m: 10, map_half_span_deg: 0.1, tracked: true, last_viewed: T0, silent: false, record_since: T0,
    short_record: false, variables: ["wind"],
    models: [{ id: "om_a", label: "Model A", group: "atmos", provider: "dwd", kind: "regional", resolution_km: 2,
      max_lead_h: 48, domain: null }],
  },
  track: { station: "LDRI", tracked: true, loading: false, silent: false },
  scores: { station: "LDRI", var: "wind", since: T0, until: T0 + 60 * H,
    buckets: [{ lead_from_h: 0, lead_to_h: 24, models: [ROW] }, { lead_from_h: 24, lead_to_h: 48, models: [ROW] }] },
  series: { station: "LDRI", var: "wind", since: T0, until: T0 + 60 * H, bucket: [0, 24],
    observations: HOURS.map((i) => ({ t: T0 + i * H, wspd: 10 + 5 * Math.sin(i / 4), wdir: 90 })),
    models: { om_a: HOURS.map((i) => ({ t: T0 + i * H, wspd: 11 + 4 * Math.sin(i / 4 + 0.3), wdir: 100 })) } },
  status: { busy: false, phase: "", done: 0, total: 0, step: "", current: "", started_at: 0, finished_at: T0 },
  model_cells: { station: "LDRI", cells: {} },
  recent: { stations: [{ id: "LDRI", name: "Rijeka", viewed: T0 }, { id: "LDSP", name: "Split airport", viewed: T0 - H }] },
};

function fakeFetch(url: string): Promise<Response> {
  const name = String(url).split("?")[0]?.replace("api/", "") ?? "";
  return Promise.resolve(new Response(JSON.stringify(ANSWERS[name] ?? {}), { status: 200 }));
}

describe("the page", () => {
  it("opens a station and draws every view", async () => {
    vi.stubGlobal("fetch", vi.fn(fakeFetch));
    vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
    // happy-dom lays nothing out: every element gets the chart's size.
    const box = { width: 800, height: 400, top: 0, left: 0, right: 800, bottom: 400, x: 0, y: 0 };
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ ...box, toJSON: () => box } as DOMRect);
    const wrapper = mount(App, { global: { plugins: [i18n], stubs: { StationMap: true } } });
    await flushPromises();
    await flushPromises();
    const text = wrapper.text();
    expect(text).toContain("Rijeka");
    expect(text).toContain("Model A");
    expect(text).toContain("By the sea.");
    // The station pane: the station tab first, the local situation behind the second tab.
    const paneTabs = wrapper.findAll(".station-pane [role=tab]");
    expect(paneTabs.map((b) => b.text())).toEqual(["Station", "Local situation"]);
    await paneTabs[1]?.trigger("click");
    expect(wrapper.find(".explain-tab").attributes("style") ?? "").not.toContain("display: none");
    expect(wrapper.find(".station-tab").attributes("style")).toContain("display: none");
    expect(wrapper.findAll("tbody tr").length).toBe(1);
    // The scientific view: its columns and the analysis tabs.
    // The settings pane: search, map of all stations, period, lead time, view.
    expect(wrapper.find("aside input[type=search]").exists()).toBe(true);
    // The stations viewed last, by anyone; the open one is marked.
    expect(wrapper.find("aside .recent").text()).toContain("Split airport");
    expect(wrapper.find("aside .recent [aria-current=true]").text()).toContain("Rijeka");
    await wrapper.findAll("aside button").find((b) => b.text().includes("Map of all stations"))?.trigger("click");
    const { useMapView } = await import("./composables/useMapView");
    expect(useMapView().expanded.value).toBe(true);
    useMapView().closeFullMap();
    expect(wrapper.findAll("aside .grid-buttons button").length).toBe(2);
    const sci = wrapper.findAll("aside .segmented button").find((b) => b.text() === "Scientific");
    await sci?.trigger("click");
    expect(wrapper.text()).toContain("± 0.3");
    // The method opens over the page and closes again.
    await wrapper.find(".method-button").trigger("click");
    expect(document.body.querySelector("[role=dialog]")?.textContent).toContain("Diebold-Mariano");
    (document.body.querySelector("[role=dialog] .head button") as HTMLButtonElement).click();
    await flushPromises();
    expect(document.body.querySelector("[role=dialog]")).toBeNull();
    expect(wrapper.text()).toContain("+30 %");
    // Each tab draws its marks: lines or points.
    const drawn: Record<string, number> = {};
    for (const tab of ["Lead time", "Scatter", "Daily cycle", "Taylor diagram", "Time series"]) {
      await wrapper.findAll(".chart-tabs button").find((b) => b.text() === tab)?.trigger("click");
      expect(wrapper.find(".chart-tabs [aria-selected=true]").text()).toBe(tab);
      drawn[tab] = wrapper.findAll(".chart-box polyline, .chart-box circle").length;
    }
    // Lead: line + 2 points; scatter: 60 hours; Taylor: 3 rings + measurement + model.
    expect(drawn).toEqual({ "Lead time": 3, Scatter: 60, "Daily cycle": 1, "Taylor diagram": 5, "Time series": 2 });
    // The about page has its own address and comes back to the same selection.
    expect(wrapper.find("footer span").text()).toBe("© SailRouter 2026");
    await wrapper.find("footer a").trigger("click");
    expect(location.pathname).toBe(`${import.meta.env.BASE_URL}about`);
    expect(wrapper.text()).toContain("anares.ai GmbH");
    expect(wrapper.text()).toContain("CC BY 4.0");
    await wrapper.find(".about .back").trigger("click");
    expect(location.pathname).toBe(import.meta.env.BASE_URL);
    expect(location.search).toContain("station=LDRI");
    wrapper.unmount();
  });
});
