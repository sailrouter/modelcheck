// The station map's data and look: stations as GeoJSON points, their
// circle styles, the OpenStreetMap raster style, and a region's bounds.

import type { FeatureCollection } from "geojson";
import type {
  CircleLayerSpecification, ExpressionSpecification, FilterSpecification, LngLatBoundsLike, StyleSpecification,
} from "maplibre-gl";

import type { StationSummary } from "../api/client";
import {
  BACKGROUND_SATELLITE, type Background, DARK_TILES, MAP_REGION_ALL, MAP_STYLE_VERSION, MARKER_BASE, MARKER_FILL,
  MARKER_FILL_OTHER, MARKER_HALO, MARKER_KINDS, MARKER_OPACITY, MARKER_SELECTED, MARKER_TRACKED,
  SATELLITE_ATTRIBUTION, SATELLITE_MAX_ZOOM, SATELLITE_TILE_URL, TILE_ATTRIBUTION, TILE_MAX_ZOOM, TILE_SIZE_PX,
  TILE_URL, WORLD_BOUNDS,
} from "../config";

// MapLibre ids of the style's sources and layers.
const SOURCE_TILES = "osm";
const SOURCE_SATELLITE = "satellite";
export const SOURCE_STATIONS = "stations";
export const LAYER_TILES = "osm";
const LAYER_SATELLITE = "satellite";
export const LAYER_STATIONS = "stations";
const LAYER_SELECTED = "selected";
const LAYER_HALO = "halo";
// The layers that show the selected station (halo below, marker on top).
export const SELECTED_LAYERS = [LAYER_HALO, LAYER_SELECTED];


export function baseStyle(background: Background): StyleSpecification {
  // Both backgrounds, only the chosen one visible (backgroundVisibility switches them).
  const visible = backgroundVisibility(background);
  return {
    version: MAP_STYLE_VERSION,
    sources: {
      // Credits come from backgroundCredit: MapLibre does not update them when only visibility changes.
      [SOURCE_TILES]: { type: "raster", tiles: [TILE_URL], tileSize: TILE_SIZE_PX, maxzoom: TILE_MAX_ZOOM },
      [SOURCE_SATELLITE]: {
        type: "raster", tiles: [SATELLITE_TILE_URL], tileSize: TILE_SIZE_PX, maxzoom: SATELLITE_MAX_ZOOM,
      },
    },
    layers: [
      { id: LAYER_TILES, type: "raster", source: SOURCE_TILES, layout: { visibility: visible[LAYER_TILES] } },
      { id: LAYER_SATELLITE, type: "raster", source: SOURCE_SATELLITE, layout: { visibility: visible[LAYER_SATELLITE] } },
    ],
  };
}

export function backgroundCredit(background: Background): string {
  // The credit line of the background on show.
  return background === BACKGROUND_SATELLITE ? SATELLITE_ATTRIBUTION : TILE_ATTRIBUTION;
}

export function backgroundVisibility(background: Background): Record<string, "visible" | "none"> {
  // Which background layer shows: the street map or the satellite imagery.
  const satellite = background === BACKGROUND_SATELLITE;
  return { [LAYER_TILES]: satellite ? "none" : "visible", [LAYER_SATELLITE]: satellite ? "visible" : "none" };
}

export function tilePaint(dark: boolean): Record<string, number> {
  // Dark theme: the bright tiles inverted and turned back to a blue sea.
  if (!dark) return { "raster-brightness-min": 0, "raster-brightness-max": 1, "raster-hue-rotate": 0, "raster-saturation": 0 };
  return {
    "raster-brightness-min": DARK_TILES.brightnessMin, "raster-brightness-max": DARK_TILES.brightnessMax,
    "raster-hue-rotate": DARK_TILES.hueRotate, "raster-saturation": DARK_TILES.saturation,
  };
}

export function stationFeatures(stations: StationSummary[], tracked: Set<string>): FeatureCollection {
  const features: FeatureCollection["features"] = [];
  for (const s of stations) {
    features.push({
      type: "Feature",
      geometry: { type: "Point", coordinates: [s.lon, s.lat] },
      properties: { id: s.id, name: s.name, kind: s.kind, source: s.source, tracked: tracked.has(s.id) },
    });
  }
  return { type: "FeatureCollection", features };
}

function fillOf(kind: string): string {
  return MARKER_FILL[kind] ?? MARKER_FILL_OTHER;
}

function kindColours(): ExpressionSpecification {
  // One fill colour per station kind (MARKER_KINDS), grey for anything else.
  const [airport = "", buoy = "", fixed = "", oilrig = "", moored = ""] = MARKER_KINDS;
  return ["match", ["get", "kind"], airport, fillOf(airport), buoy, fillOf(buoy), fixed, fillOf(fixed),
    oilrig, fillOf(oilrig), moored, fillOf(moored), MARKER_FILL_OTHER];
}

export function stationsFilter(hiddenKinds: Iterable<string>, hiddenSources: Iterable<string>): FilterSpecification {
  // The stations whose kind and provider are both switched on.
  return ["all",
    ["!", ["in", ["get", "kind"], ["literal", [...hiddenKinds]]]],
    ["!", ["in", ["get", "source"], ["literal", [...hiddenSources]]]]];
}

export function stationsLayer(): CircleLayerSpecification {
  // Every station; tracked ones larger with a dark ring, drawn on top.
  const tracked: ExpressionSpecification = ["boolean", ["get", "tracked"], false];
  return {
    id: LAYER_STATIONS, type: "circle", source: SOURCE_STATIONS,
    layout: { "circle-sort-key": ["case", tracked, 1, 0] },
    paint: {
      "circle-color": kindColours(),
      "circle-radius": ["case", tracked, MARKER_TRACKED.radius, MARKER_BASE.radius],
      "circle-stroke-color": ["case", tracked, MARKER_TRACKED.stroke, MARKER_BASE.stroke],
      "circle-stroke-width": ["case", tracked, MARKER_TRACKED.width, MARKER_BASE.width],
      "circle-opacity": MARKER_OPACITY,
    },
  };
}

export function selectedLayer(id: string): CircleLayerSpecification {
  return {
    id: LAYER_SELECTED, type: "circle", source: SOURCE_STATIONS, filter: ["==", ["get", "id"], id],
    paint: {
      "circle-color": MARKER_SELECTED.fill, "circle-radius": MARKER_SELECTED.radius,
      "circle-stroke-color": MARKER_SELECTED.stroke, "circle-stroke-width": MARKER_SELECTED.width,
    },
  };
}

export function haloLayer(id: string): CircleLayerSpecification {
  return {
    id: LAYER_HALO, type: "circle", source: SOURCE_STATIONS, filter: ["==", ["get", "id"], id],
    paint: { "circle-color": MARKER_HALO.fill, "circle-radius": MARKER_HALO.radius, "circle-opacity": MARKER_HALO.opacity },
  };
}

export function regionBounds(stations: StationSummary[], region: string): LngLatBoundsLike {
  // The box round a region's stations, or the whole world.
  if (region === MAP_REGION_ALL) return WORLD_BOUNDS;
  let west = Infinity;
  let south = Infinity;
  let east = -Infinity;
  let north = -Infinity;
  for (const s of stations) {
    if (s.region !== region) continue;
    west = Math.min(west, s.lon);
    east = Math.max(east, s.lon);
    south = Math.min(south, s.lat);
    north = Math.max(north, s.lat);
  }
  return west <= east ? [[west, south], [east, north]] : WORLD_BOUNDS;
}
