<script setup lang="ts">
// The station map (MapLibre, OpenStreetMap tiles). Small in the card,
// zoomed to the station; "Map of all stations" in the settings pane lays it
// over the page, and a click on a station selects it and shrinks the map back.
import "maplibre-gl/dist/maplibre-gl.css";

import {
  type GeoJSONSource, Map as MapLibreMap, type MapLayerMouseEvent, NavigationControl, Popup, setWorkerUrl,
} from "maplibre-gl";
// MapLibre reads GeoJSON (the stations) in a web worker it looks for next to
// its own file; bundled, that file is not there, so its address is given here.
// Without it the tiles still show, but no station does.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

import {
  MAP_FIT_PADDING_PX, MAP_REGION_ALL, MAP_WIDE_SPAN_DEG, MAP_ZOOM_COAST, MAP_ZOOM_WIDE, MARKER_FILL, MARKER_KINDS,
} from "../config";
import { useCatalogue } from "../composables/useCatalogue";
import { useMapView } from "../composables/useMapView";
import { useSelection } from "../composables/useSelection";
import { useText } from "../composables/useText";
import { useTheme } from "../composables/useTheme";
import {
  baseStyle, LAYER_SELECTED, LAYER_STATIONS, LAYER_TILES, regionBounds, selectedLayer, SOURCE_STATIONS,
  stationFeatures, stationsLayer, tilePaint,
} from "../utils/mapData";

setWorkerUrl(workerUrl);

const { t, locale, kindText, regionText } = useText();
const catalogue = useCatalogue();
const selection = useSelection();
const { isDark } = useTheme();
const container = ref<HTMLElement | null>(null);
const { expanded, closeFullMap } = useMapView();
let map: MapLibreMap | null = null;
const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10 });

// The sea areas that hold at least one station, then "All".
const regions = computed(() => {
  const present = new Set(catalogue.stations.value.map((s) => s.region));
  return [...catalogue.regions.value.filter((r) => present.has(r)), MAP_REGION_ALL];
});

function stationsData() {
  return stationFeatures(catalogue.stations.value, new Set(catalogue.tracked.value));
}

function focusStation(): void {
  // Close to a coastal station, wider round a buoy.
  const s = selection.station.value;
  if (!s || !map) return;
  const zoom = s.map_half_span_deg >= MAP_WIDE_SPAN_DEG ? MAP_ZOOM_WIDE : MAP_ZOOM_COAST;
  map.jumpTo({ center: [s.lon, s.lat], zoom });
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
  map.addLayer(selectedLayer(selection.stationId.value));
  applyTheme();
  map.on("click", LAYER_STATIONS, onStationClick);
  map.on("mousemove", LAYER_STATIONS, onStationHover);
  map.on("mouseleave", LAYER_STATIONS, onStationLeave);
}

async function onStationClick(event: MapLayerMouseEvent): Promise<void> {
  const id = event.features?.[0]?.properties?.id;
  if (typeof id !== "string") return;
  const wasExpanded = expanded.value;
  await selection.selectStation(id, locale.value);
  if (wasExpanded) closeFullMap();  // back to the card, centred on the station
}

function onStationHover(event: MapLayerMouseEvent): void {
  const props = event.features?.[0]?.properties;
  if (!map || !props) return;
  map.getCanvas().style.cursor = "pointer";
  popup.setLngLat(event.lngLat).setText(`${props.name} (${props.id}) · ${kindText(String(props.kind))}`).addTo(map);
}

function onStationLeave(): void {
  if (map) map.getCanvas().style.cursor = "";
  popup.remove();
}

async function onExpanded(open: boolean): Promise<void> {
  // Full size: the station's sea area; back in the card: centred on the station.
  await nextTick();
  map?.resize();
  if (open) fitRegion(selection.station.value?.region ?? MAP_REGION_ALL);
  else focusStation();
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape" && expanded.value) closeFullMap();
}

onMounted(() => {
  if (!container.value) return;
  map = new MapLibreMap({ container: container.value, style: baseStyle(), center: [0, 30], zoom: 1 });
  map.addControl(new NavigationControl({ showCompass: false }));
  map.on("load", onLoad);
  focusStation();
  document.addEventListener("keydown", onKey);
});

onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKey);
  map?.remove();
});

watch(selection.station, (s, before) => {
  if (map?.getLayer(LAYER_SELECTED)) map.setFilter(LAYER_SELECTED, ["==", ["get", "id"], selection.stationId.value]);
  if (!expanded.value && s?.id !== before?.id) focusStation();
});
watch([catalogue.stations, catalogue.tracked], () => {
  (map?.getSource(SOURCE_STATIONS) as GeoJSONSource | undefined)?.setData(stationsData());
});
watch(expanded, onExpanded);
watch(isDark, () => {
  if (map?.getLayer(LAYER_TILES)) applyTheme();
});
</script>

<template>
  <div class="map-wrap" :class="{ expanded }">
    <div v-if="expanded" class="map-bar">
      <strong>{{ t("map.allStations") }}</strong>
      <span class="regions">
        <button v-for="r in regions" :key="r" type="button" class="btn-small" @click="fitRegion(r)">
          {{ r === MAP_REGION_ALL ? t("map.all") : regionText(r) }}
        </button>
      </span>
      <span class="legend">
        <span v-for="kind in MARKER_KINDS" :key="kind"><i :style="{ background: MARKER_FILL[kind] }" />{{ kindText(kind) }}</span>
        <span><i class="tracked" />{{ t("map.tracked") }}</span>
      </span>
      <span class="muted">{{ t("map.clickHint") }}</span>
      <button type="button" class="close" :title="t('map.closeTitle')" @click="closeFullMap">{{ t("map.close") }}</button>
    </div>
    <div ref="container" class="map" role="application" :aria-label="t('map.aria')" />
  </div>
</template>

<style scoped>
.map-wrap { position: relative; }
.map { width: 100%; height: 200px; border-radius: 4px; background: var(--theme-bg-elevated); overflow: hidden; }
.map-wrap.expanded {
  position: fixed; inset: 56px 16px 16px 16px; z-index: 1100; background: var(--theme-bg-base);
  border: 1px solid var(--theme-border-subtle); border-radius: 8px; display: flex; flex-direction: column;
  box-shadow: var(--shadow-2xl); overflow: hidden;
}
.expanded .map { flex: 1; height: auto; border-radius: 0; }
.map-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding: 10px 20px;
  border-bottom: 1px solid var(--theme-border-subtle); background: var(--theme-bg-overlay); }
.map-bar strong { font-size: 16px; font-weight: 600; }
.regions { display: flex; flex-wrap: wrap; gap: 4px; }
.legend { display: flex; gap: 12px; color: var(--theme-text-muted); }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 4px; vertical-align: middle; }
.legend i.tracked { background: #fff; border: 2px solid #0f172a; }
.close { margin-left: auto; }
:deep(.maplibregl-popup-content) { padding: 4px 8px; font-size: 13px; background: var(--theme-bg-overlay);
  color: var(--theme-text-primary); box-shadow: var(--shadow-lg); }
:deep(.maplibregl-popup-tip) { display: none; }
</style>
