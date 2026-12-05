// The station map's data and look: stations as GeoJSON points, their
// circle styles, the OpenStreetMap raster style, and a region's bounds.

import type { FeatureCollection } from "geojson";
import type {
  CircleLayerSpecification, ExpressionSpecification, LngLatBoundsLike, StyleSpecification,
} from "maplibre-gl";

import type { StationSummary } from "../api/client";
import {
  DARK_TILES, MAP_REGION_ALL, MARKER_BASE, MARKER_FILL, MARKER_KINDS, MARKER_SELECTED, MARKER_TRACKED,
  TILE_ATTRIBUTION, TILE_MAX_ZOOM, TILE_SIZE_PX, TILE_URL, WORLD_BOUNDS,
} from "../config";

export const SOURCE_TILES = "osm";
export const SOURCE_STATIONS = "stations";
export const LAYER_TILES = "osm";
export const LAYER_STATIONS = "stations";
export const LAYER_SELECTED = "selected";
const DEFAULT_FILL = MARKER_FILL.airport ?? "#64748b";
const MARKER_OPACITY = 0.9;

export function baseStyle(): StyleSpecification {
  return {
    version: 8,
    sources: {
      [SOURCE_TILES]: {
        type: "raster", tiles: [TILE_URL], tileSize: TILE_SIZE_PX, maxzoom: TILE_MAX_ZOOM, attribution: TILE_ATTRIBUTION,
      },
    },
    layers: [{ id: LAYER_TILES, type: "raster", source: SOURCE_TILES }],
  };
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
      properties: { id: s.id, name: s.name, kind: s.kind, tracked: tracked.has(s.id) },
    });
  }
  return { type: "FeatureCollection", features };
}

function fillOf(kind: string): string {
  return MARKER_FILL[kind] ?? DEFAULT_FILL;
}

function kindColours(): ExpressionSpecification {
  // One fill colour per station kind (MARKER_KINDS), grey for anything else.
  const [airport = "", buoy = "", fixed = "", oilrig = ""] = MARKER_KINDS;
  return ["match", ["get", "kind"], airport, fillOf(airport), buoy, fillOf(buoy), fixed, fillOf(fixed),
    oilrig, fillOf(oilrig), DEFAULT_FILL];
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
