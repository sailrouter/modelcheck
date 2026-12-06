<script setup lang="ts">
// The station map (MapLibre, OpenStreetMap tiles). Small in the card,
// zoomed to the station and as tall as the card allows. "Map of all
// stations" in the settings pane lays it over the page showing the station's
// sea area; a click on the small map does the same centred on the station.
// The selected station carries a halo; a click on a station selects it and
// shrinks the map back.
import "maplibre-gl/dist/maplibre-gl.css";

import {
  AttributionControl, type GeoJSONSource, Map as MapLibreMap, type MapLayerMouseEvent, type MapMouseEvent,
  NavigationControl, Popup, setWorkerUrl,
} from "maplibre-gl";
// MapLibre reads GeoJSON (the stations) in a web worker it looks for next to
// its own file; bundled, that file is not there, so its address is given here.
// Without it the tiles still show, but no station does.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

import {
  type Background, BACKGROUND_STORAGE_KEY, BACKGROUNDS, MAP_FIT_PADDING_PX, MAP_REGION_ALL, MAP_START,
  MAP_WIDE_SPAN_DEG, MAP_ZOOM_COAST, MAP_ZOOM_FOCUS, MAP_ZOOM_WIDE,
} from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useElementSize } from "../composables/useElementSize";
import { useMapFilter } from "../composables/useMapFilter";
import { useMapView } from "../composables/useMapView";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";
import { useTheme } from "../composables/useTheme";
import {
  backgroundCredit, backgroundVisibility, baseStyle, haloLayer, LAYER_STATIONS, LAYER_TILES, regionBounds,
  SELECTED_LAYERS, selectedLayer, SOURCE_STATIONS, stationFeatures, stationsFilter, stationsLayer, tilePaint,
} from "../utils/mapData";
import MapFilter from "./MapFilter.vue";

setWorkerUrl(workerUrl);

const { t, locale, kindText } = useText();
const { hiddenKinds, hiddenSources } = useMapFilter();
const catalogue = useCatalogue();
const selection = useSelection();
const { isDark } = useTheme();
const container = ref<HTMLElement | null>(null);
const { height: mapHeight, width: mapWidth } = useElementSize(container);
const { expanded, centred, openFullMap, closeFullMap } = useMapView();
let map: MapLibreMap | null = null;
const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10 });
// Street map or satellite imagery, kept per browser.
const background = ref<Background>(storedBackground());

function storedBackground(): Background {
  const saved = localStorage.getItem(BACKGROUND_STORAGE_KEY);
  return BACKGROUNDS.find((b) => b === saved) ?? BACKGROUNDS[0];
}

let credit: AttributionControl | null = null;

function showCredit(): void {
  // The credit line of the background on show, swapped with the background.
  if (!map) return;
  if (credit) map.removeControl(credit);
  credit = new AttributionControl({ compact: true, customAttribution: backgroundCredit(background.value) });
  map.addControl(credit);
}

function setBackground(next: Background): void {
  background.value = next;
  localStorage.setItem(BACKGROUND_STORAGE_KEY, next);
  for (const [layer, visibility] of Object.entries(backgroundVisibility(next))) {
    if (map?.getLayer(layer)) map.setLayoutProperty(layer, "visibility", visibility);
  }
  showCredit();
}

function applyFilter(): void {
  // Only the kinds and providers switched on (the selected station always shows, in its own layers).
  if (map?.getLayer(LAYER_STATIONS)) map.setFilter(LAYER_STATIONS, stationsFilter(hiddenKinds.value, hiddenSources.value));
}

function stationsData() {
  return stationFeatures(catalogue.stations.value, new Set(catalogue.tracked.value));
}

function focusStation(zoomOverride?: number): void {
  // Close to a coastal station, wider round a buoy (or at the given zoom).
  const s = selection.station.value;
  if (!s || !map) return;
  const zoom = s.map_half_span_deg >= MAP_WIDE_SPAN_DEG ? MAP_ZOOM_WIDE : MAP_ZOOM_COAST;
  map.jumpTo({ center: [s.lon, s.lat], zoom: zoomOverride ?? zoom });
}

function fitRegion(region: string): void {
  map?.fitBounds(regionBounds(catalogue.stations.value, region), { padding: MAP_FIT_PADDING_PX, duration: 0 });
}

function applyTheme(): void {
  for (const [name, value] of Object.entries(tilePaint(isDark.value))) {
    map?.setPaintProperty(LAYER_TILES, name as "raster-saturation", value);
  }
}

function onLoad(): void {
  if (!map) return;
  map.addSource(SOURCE_STATIONS, { type: "geojson", data: stationsData() });
  map.addLayer(stationsLayer());
  map.addLayer(haloLayer(selection.stationId.value));
  map.addLayer(selectedLayer(selection.stationId.value));
  applyFilter();
  applyTheme();
  map.on("click", onMapClick);
  map.on("click", LAYER_STATIONS, onStationClick);
  map.on("mousemove", LAYER_STATIONS, onStationHover);
  map.on("mouseleave", LAYER_STATIONS, onStationLeave);
}

function onMapClick(event: MapMouseEvent): void {
  // The small map, clicked beside the stations: open it large, centred on the station.
  if (!map || expanded.value) return;
  if (map.queryRenderedFeatures(event.point, { layers: [LAYER_STATIONS] }).length) return;
  openFullMap(true);
}

async function onStationClick(event: MapLayerMouseEvent): Promise<void> {
  const id = event.features?.[0]?.properties?.id;
  if (typeof id !== "string") return;
  const wasExpanded = expanded.value;
  // On the small map the station's own marker sits in the middle: a click on it enlarges the map too.
  if (!wasExpanded && id === selection.stationId.value) {
    openFullMap(true);
    return;
  }
  await selection.selectStation(id, locale.value);
  if (wasExpanded) closeFullMap();  // back to the card, centred on the station
}

function onStationHover(event: MapLayerMouseEvent): void {
  const props = event.features?.[0]?.properties;
  if (!map || !props) return;
  map.getCanvas().style.cursor = "pointer";
  const text = [`${props.name} (${props.id})`, kindText(String(props.kind)), t(`map.source.${String(props.source)}`)];
  popup.setLngLat(event.lngLat).setText(text.join(" · ")).addTo(map);
}

function onStationLeave(): void {
  if (map) map.getCanvas().style.cursor = "";
  popup.remove();
}

async function onExpanded(open: boolean): Promise<void> {
  // Full size: centred on the station (opened from the small map) or its sea
  // area (from the settings pane); back in the card: centred on the station.
  await nextTick();
  map?.resize();
  if (open && centred.value) focusStation(MAP_ZOOM_FOCUS);
  else if (open) fitRegion(selection.station.value?.region ?? MAP_REGION_ALL);
  else focusStation();
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape" && expanded.value) closeFullMap();
}

onMounted(() => {
  if (!container.value) return;
  map = new MapLibreMap({
    container: container.value, style: baseStyle(background.value), center: MAP_START.center, zoom: MAP_START.zoom,
    attributionControl: false,
  });
  map.addControl(new NavigationControl({ showCompass: false }));
  showCredit();
  // As soon as the style is read, not after the first tiles ("load"): slow
  // satellite tiles would hold back the stations and the click handlers.
  map.once("style.load", onLoad);
  focusStation();
  document.addEventListener("keydown", onKey);
});

onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKey);
  map?.remove();
});

watch(selection.station, (s, before) => {
  for (const layer of SELECTED_LAYERS) {
    if (map?.getLayer(layer)) map.setFilter(layer, ["==", ["get", "id"], selection.stationId.value]);
  }
  if (!expanded.value && s?.id !== before?.id) focusStation();
});
// The card's splitter changes the small map's size: MapLibre redraws for it.
watch([mapHeight, mapWidth], () => map?.resize());
watch([catalogue.stations, catalogue.tracked], () => {
  (map?.getSource(SOURCE_STATIONS) as GeoJSONSource | undefined)?.setData(stationsData());
});
watch(expanded, onExpanded);
watch([hiddenKinds, hiddenSources], applyFilter);
watch(isDark, () => {
  if (map?.getLayer(LAYER_TILES)) applyTheme();
});
</script>

<template>
  <div class="map-wrap" :class="{ expanded }" :title="expanded ? undefined : t('map.enlargeTitle')">
    <div v-if="expanded" class="map-bar">
      <div class="bar-head">
        <strong>{{ t("map.allStations") }}</strong>
        <span class="legend"><i class="tracked" />{{ t("map.tracked") }}</span>
        <span class="muted">{{ t("map.clickHint") }}</span>
        <button type="button" class="close" :title="t('map.closeTitle')" @click="closeFullMap">{{ t("map.close") }}</button>
      </div>
      <MapFilter />
    </div>
    <div ref="container" class="map" role="application" :aria-label="t('map.aria')" />
    <!-- Outside the map's canvas, so a click here never enlarges the small map. -->
    <div class="segmented backgrounds" role="group" :aria-label="t('map.background.aria')">
      <button
        v-for="b in BACKGROUNDS" :key="b" type="button" :aria-pressed="background === b" @click="setBackground(b)"
      >{{ t(`map.background.${b}`) }}</button>
    </div>
  </div>
</template>

<style scoped>
/* In the card the map takes the height the card's splitter leaves it (200 px before any drag). */
.map-wrap { position: relative; flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }
.map { width: 100%; flex: 1 1 200px; min-height: 120px; border-radius: 4px; background: var(--theme-bg-elevated);
  overflow: hidden; }
.map-wrap:not(.expanded) :deep(.maplibregl-canvas) { cursor: zoom-in; }
/* Street map / satellite switch, top left over the map (below the large map's bar). */
.backgrounds { position: absolute; left: 8px; top: 8px; z-index: 2; box-shadow: var(--shadow-lg); }
.expanded .backgrounds { top: auto; bottom: 16px; left: 16px; }
.backgrounds button { padding: 2px 8px; font-size: 12px; }
.map-wrap.expanded {
  position: fixed; inset: 56px 16px 16px 16px; z-index: 1100; background: var(--theme-bg-base);
  border: 1px solid var(--theme-border-subtle); border-radius: 8px; display: flex; flex-direction: column;
  box-shadow: var(--shadow-2xl); overflow: hidden;
}
.expanded .map { flex: 1; border-radius: 0; }
/* The large map's bar: title, legend and close on one line, the selector below. */
.map-bar { display: flex; flex-direction: column; gap: 8px; padding: 10px 20px;
  border-bottom: 1px solid var(--theme-border-subtle); background: var(--theme-bg-overlay); }
.bar-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; }
.map-bar strong { font-size: 16px; font-weight: 600; }
.legend { display: flex; align-items: center; color: var(--theme-text-muted); }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 4px; vertical-align: middle; }
.legend i.tracked { background: #fff; border: 2px solid #0f172a; }
.close { margin-left: auto; }
:deep(.maplibregl-popup-content) { padding: 4px 8px; font-size: 13px; background: var(--theme-bg-overlay);
  color: var(--theme-text-primary); box-shadow: var(--shadow-lg); }
:deep(.maplibregl-popup-tip) { display: none; }
</style>
