#!/usr/bin/env python3
"""Build the worldwide station catalogue (stations_world.json).

Offline tool, not part of the server. It needs Shapely, pyshp and netCDF4,
and the GSHHG coastline (high resolution, level 1; download in the README):

    uv run --no-project --with shapely --with pyshp --with netcdf4 \
        python backend/tools/build_stations.py path/to/GSHHS_shp/h/GSHHS_h_L1.shp

It stands alone (no import from the modelcheck package), so it runs
without the backend's environment.

Sources:
  - every METAR station of aviationweather.gov (stations.cache.json.gz; NOAA,
    public domain)
  - every active NDBC station that reports weather (activestations.xml;
    NOAA, public domain)
  - every moored platform of the Copernicus Marine In Situ TAC's global
    near-real-time product (index_latest.txt) that measures wind or waves;
    those NDBC already serves are left to NDBC. Name and WMO number come
    from each platform's newest file. Generated using E.U. Copernicus
    Marine Service Information.

A station is kept when it lies in the sea (a buoy or platform, at any
distance offshore) or on land within COAST_MAX_KM of the coastline. The
coastline is GSHHG level 1 (sea against land), so lake shores do not
count.

It must also really send measurements: the station lists name every
ICAO code and NDBC id, including military airfields that publish nothing,
seasonal airports and wave-only buoys.
  - METAR: in aviationweather.gov's current-reports file (the last 1-2
    hours) with a wind, or else at least one report with a wind in the
    last REPORT_LOOKBACK_H (asked in batches, for airports closed at night).
  - NDBC: a wind speed in the latest report of latest_obs.txt.
  - Copernicus: wind or wave height among its parameters, and data newer
    than REPORT_LOOKBACK_H in the index.
Run it again now and then; station lists change slowly.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path
from typing import Any

import netCDF4
import shapefile  # pyshp
from shapely import STRtree, box, prepared
from shapely.geometry import LineString, Point, shape
from shapely.ops import nearest_points

# backend/tools/ -> backend/data/stations_world.json
OUT_FILE = Path(__file__).resolve().parents[1] / "data" / "stations_world.json"
METAR_URL = "https://aviationweather.gov/data/cache/stations.cache.json.gz"
NDBC_URL = "https://www.ndbc.noaa.gov/activestations.xml"
# Where the GSHHG coastline is found when no path is given as an argument.
GSHHG_ENV = "MODELCHECK_GSHHG"
USER_AGENT = "modelcheck/1.0"
# The station lists and the Copernicus index are large: generous per request.
FETCH_TIMEOUT_S = 120
COAST_MAX_KM = 2.0
EARTH_RADIUS_KM = 6371.0
# Degrees of latitude per km; the search box round a station is this many km wide.
KM_PER_DEG_LAT = 111.32
SEARCH_KM = COAST_MAX_KM * 1.5
# Points per coastline piece in the distance index.
CHUNK_POINTS = 64
# Floor for cos(latitude) when widening the search box near the poles.
MIN_COS_LAT = 0.05
NDBC_KINDS = {"buoy": "buoy", "fixed": "fixed", "oilrig": "oilrig"}
# Which stations really report (see the module text).
METAR_NOW_URL = "https://aviationweather.gov/data/cache/metars.cache.csv.gz"
METAR_API_URL = "https://aviationweather.gov/api/data/metar"
NDBC_LATEST_URL = "https://www.ndbc.noaa.gov/data/latest_obs/latest_obs.txt"
REPORT_LOOKBACK_H = 72
# Airports per request when asking for the last days; the API stops at
# METAR_API_CAP reports, so a full answer is split and asked again.
METAR_BATCH = 20
METAR_API_CAP = 400
# Pause between API requests, to be gentle with aviationweather.gov; it
# answers 502 now and then, so a request is tried METAR_TRIES times with
# METAR_RETRY_PAUSE_S between tries.
METAR_PAUSE_S = 0.5
METAR_TRIES = 5
METAR_RETRY_PAUSE_S = 3.0
NDBC_WSPD_COLUMN = 9
NDBC_MISSING = "MM"
# Copernicus Marine In Situ TAC, global near-real-time product (public over HTTPS).
COPERNICUS_BASE_URL = "https://s3.waw3-1.cloudferro.com/mdl-native-01/native/"
COPERNICUS_INDEX_URL = (COPERNICUS_BASE_URL + "INSITU_GLO_PHYBGCWAV_DISCRETE_MYNRT_013_030/"
                        "cmems_obs-ins_glo_phybgcwav_mynrt_na_irr_202311/index_latest.txt")
# Index columns: file path, latitude, longitude, end of the data, institution, parameters.
CM_COL_FILE, CM_COL_LAT, CM_COL_LON, CM_COL_END, CM_COL_INST, CM_COL_PARAMS = 1, 2, 4, 7, 8, 11
# Time series files of moored platforms: <centre>_TS_MO_<platform>_<day>.nc.
CM_MOORED = "_TS_MO_"
CM_WIND = frozenset({"WSPD"})
CM_WAVES = frozenset({"VHM0", "VAVH", "VGHS"})
# platform_name values that name no place; the platform code stands in for them.
CM_GENERIC_NAMES = frozenset({"", "moored buoy", "meteo mooring", "other met moored buoy", "wavebuoy"})
# Name of a platform whose code is a bare number (and whose file names none).
CM_NUMBERED_NAME = "Moored platform {code}"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310 (fixed https URLs)
    with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_S) as resp:  # noqa: S310
        return resp.read()


def metar_stations() -> list[dict[str, Any]]:
    """Every METAR-reporting station with an ICAO id and a position."""
    raw = json.loads(gzip.decompress(fetch(METAR_URL)))
    out = []
    for s in raw:
        if not s.get("icaoId") or "METAR" not in (s.get("siteType") or []):
            continue
        if s.get("lat") is None or s.get("lon") is None:
            continue
        elev = s.get("elev")
        out.append({"id": s["icaoId"], "name": s.get("site") or s["icaoId"], "lat": float(s["lat"]),
                    "lon": float(s["lon"]), "source": "metar", "kind": "airport",
                    "country": s.get("country") or "", "state": s.get("state") or "",
                    "elevation_m": float(elev) if elev is not None else None})
    return out


def ndbc_stations() -> list[dict[str, Any]]:
    """Every active NDBC station with weather data."""
    root = ET.fromstring(fetch(NDBC_URL))  # noqa: S314 (NOAA's own station list over https, run by hand)
    out = []
    for s in root.findall("station"):
        if s.get("met") != "y":
            continue
        kind = NDBC_KINDS.get(s.get("type", ""), "fixed")
        out.append({"id": s.get("id", "").upper(), "name": s.get("name") or s.get("id"),
                    "lat": float(s.get("lat", "nan")), "lon": float(s.get("lon", "nan")),
                    "source": "ndbc", "kind": kind, "operator": s.get("owner") or "",
                    # A buoy floats at sea level; other stations' site elevation
                    # is read from their station page when they are first tracked.
                    "elevation_m": 0.0 if kind == "buoy" else None})
    return [s for s in out if math.isfinite(s["lat"]) and math.isfinite(s["lon"])]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def coast_chunks(polys: list[Any]) -> list[LineString]:
    """Every land outline cut into short pieces, so a distance query only
    measures the few pieces near a station (Eurasia alone has hundreds of
    thousands of points at this resolution)."""
    chunks: list[LineString] = []
    for poly in polys:
        coords = list(poly.exterior.coords)
        for start in range(0, len(coords) - 1, CHUNK_POINTS):
            piece = coords[start: start + CHUNK_POINTS + 1]
            if len(piece) >= 2:
                chunks.append(LineString(piece))
    return chunks


class Coast:
    """GSHHG land polygons and coastline pieces, both indexed."""

    def __init__(self, path: Path) -> None:
        with shapefile.Reader(str(path)) as sf:
            self.polys = [shape(rec.__geo_interface__) for rec in sf.shapes()]
        self.poly_tree = STRtree(self.polys)
        self.prepared = [prepared.prep(p) for p in self.polys]
        self.chunks = coast_chunks(self.polys)
        self.chunk_tree = STRtree(self.chunks)

    def on_land(self, pt: Point) -> bool:
        return any(self.prepared[i].contains(pt) for i in self.poly_tree.query(pt))

    def coast_km(self, lat: float, lon: float) -> float | None:
        """0.0 in the sea; on land the distance to the coast when it is
        within SEARCH_KM; None for land farther inland."""
        pt = Point(lon, lat)
        if not self.on_land(pt):
            return 0.0
        dlat = SEARCH_KM / KM_PER_DEG_LAT
        dlon = dlat / max(math.cos(math.radians(lat)), MIN_COS_LAT)
        best = None
        for i in self.chunk_tree.query(box(lon - dlon, lat - dlat, lon + dlon, lat + dlat)):
            near = nearest_points(pt, self.chunks[i])[1]
            d = haversine_km(lat, lon, near.y, near.x)
            best = d if best is None else min(best, d)
        return best


def keep(stations: list[dict[str, Any]], coast: Coast) -> list[dict[str, Any]]:
    kept = []
    for s in stations:
        d = coast.coast_km(s["lat"], s["lon"])
        if d is not None and d <= COAST_MAX_KM:
            kept.append(s | {"coast_km": round(d, 2)})
    return kept


def sort_key(s: dict[str, Any]) -> tuple[str, str]:
    return (s["source"], s["id"])


# --- Which stations really report --------------------------------------------


def metar_reporting_now() -> set[str]:
    """Airports with a wind in the current-reports file (last 1-2 hours)."""
    text = gzip.decompress(fetch(METAR_NOW_URL)).decode("utf-8", errors="replace")
    return {r["station_id"] for r in csv.DictReader(io.StringIO(text)) if r.get("wind_speed_kt")}


def _metar_api(ids: list[str]) -> list[dict[str, Any]]:
    query = urllib.parse.urlencode({"ids": ",".join(ids), "format": "json",
                                    "hours": str(REPORT_LOOKBACK_H)})
    time.sleep(METAR_PAUSE_S)
    for attempt in range(1, METAR_TRIES + 1):
        try:
            data = fetch(f"{METAR_API_URL}?{query}")
        except urllib.error.HTTPError as exc:
            if attempt == METAR_TRIES or exc.code < HTTPStatus.INTERNAL_SERVER_ERROR:
                raise
            time.sleep(METAR_RETRY_PAUSE_S)
            continue
        return json.loads(data) if data.strip() else []
    return []


def metar_reported_lately(ids: list[str]) -> set[str]:
    """Of these airports, those with a wind report in the last REPORT_LOOKBACK_H.
    A batch whose answer is cut at the cap is split and asked again."""
    found: set[str] = set()
    pending = [ids[i: i + METAR_BATCH] for i in range(0, len(ids), METAR_BATCH)]
    while pending:
        batch = pending.pop()
        reports = _metar_api(batch)
        if len(reports) >= METAR_API_CAP and len(batch) > 1:
            half = len(batch) // 2
            pending += [batch[:half], batch[half:]]
            continue
        found |= {str(r["icaoId"]) for r in reports if r.get("wspd") is not None}
    return found


def ndbc_reporting() -> set[str]:
    """NDBC stations whose latest report holds a wind speed."""
    out = set()
    for line in fetch(NDBC_LATEST_URL).decode("utf-8", errors="replace").splitlines():
        cols = line.split()
        if line.startswith("#") or len(cols) <= NDBC_WSPD_COLUMN:
            continue
        if cols[NDBC_WSPD_COLUMN] != NDBC_MISSING:
            out.add(cols[0].upper())
    return out


def reporting(metar: list[dict[str, Any]], ndbc: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The stations that really send wind measurements."""
    now = metar_reporting_now()
    quiet = [s["id"] for s in metar if s["id"] not in now]
    lately = metar_reported_lately(quiet)
    wind = ndbc_reporting()
    airports = [s for s in metar if s["id"] in now or s["id"] in lately]
    buoys = [s for s in ndbc if s["id"] in wind]
    print(f"reporting: airports {len(airports)} of {len(metar)} ({len(lately)} only found in the "
          f"last {REPORT_LOOKBACK_H} h), NDBC {len(buoys)} of {len(ndbc)}")
    return airports + buoys


# --- Copernicus Marine moored platforms -------------------------------------------


def copernicus_index() -> dict[str, dict[str, Any]]:
    """Per moored platform code: its newest file, position and institution,
    and every parameter it sent in the index's 30 days."""
    text = fetch(COPERNICUS_INDEX_URL).decode("utf-8", errors="replace")
    platforms: dict[str, dict[str, Any]] = {}
    for row in csv.reader(line for line in text.splitlines() if not line.startswith("#")):
        name = row[CM_COL_FILE].rsplit("/", 1)[-1]
        if CM_MOORED not in name:
            continue
        stem = name.rsplit("_", 1)[0]
        code = stem.split(CM_MOORED, 1)[1]
        entry = platforms.setdefault(code, {"end": "", "params": set()})
        entry["params"] |= set(row[CM_COL_PARAMS].split())
        if row[CM_COL_END] > entry["end"]:
            entry.update(end=row[CM_COL_END], stem=stem, path=row[CM_COL_FILE], inst=row[CM_COL_INST],
                         lat=float(row[CM_COL_LAT]), lon=float(row[CM_COL_LON]))
    return platforms


def copernicus_stations() -> list[dict[str, Any]]:
    """The moored platforms that measure wind or waves and sent data lately."""
    newest_ok = datetime.now(UTC).timestamp() - REPORT_LOOKBACK_H * 3600
    out = []
    for code, p in copernicus_index().items():
        wind = bool(p["params"] & CM_WIND)
        if not (wind or p["params"] & CM_WAVES):
            continue
        if datetime.fromisoformat(p["end"].replace("Z", "+00:00")).timestamp() < newest_ok:
            continue
        out.append({"id": code, "name": code, "lat": p["lat"], "lon": p["lon"], "source": "copernicus",
                    "kind": "moored", "operator": p["inst"], "elevation_m": 0.0, "file": p["stem"],
                    "wind": wind, "path": p["path"]})
    print(f"Copernicus: {len(out)} moored platforms with wind or waves and recent data")
    return out


def readable_code(code: str) -> str:
    """A name made from the platform code: JurienBayInshore -> Jurien Bay
    Inshore, Barcelona-coast-buoy -> Barcelona coast buoy, HERAKLION -> Heraklion."""
    if code.isdigit():
        return CM_NUMBERED_NAME.format(code=code)
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", code).replace("-", " ").replace("_", " ")
    return words.title() if words.isupper() else words


def platform_facts(station: dict[str, Any]) -> tuple[str, str]:
    """(name, WMO number) from the platform's newest file."""
    with netCDF4.Dataset("platform.nc", memory=fetch(COPERNICUS_BASE_URL + station["path"])) as ds:
        name = str(getattr(ds, "platform_name", "")).strip()
        wmo = str(getattr(ds, "wmo_platform_code", "")).strip().upper()
    if name.lower() in CM_GENERIC_NAMES or name == station["id"]:
        name = readable_code(station["id"])
    return name, wmo


def copernicus_new(stations: list[dict[str, Any]], taken: set[str]) -> list[dict[str, Any]]:
    """The platforms no other source serves, named. `taken`: the ids of the
    METAR and NDBC stations; a platform whose code or WMO number is among
    them is left out (NDBC buoys appear in Copernicus too)."""
    out = []
    for s in stations:
        if s["id"].upper() in taken:
            continue
        try:
            name, wmo = platform_facts(s)
        except (OSError, urllib.error.URLError) as exc:
            print(f"  {s['id']}: newest file unreadable ({exc}); left out")
            continue
        if wmo in taken:
            continue
        out.append({k: v for k, v in s.items() if k != "path"} | {"name": name})
    print(f"Copernicus: {len(out)} platforms not served by NDBC")
    return out


def gshhg_file() -> Path | None:
    """The coastline shapefile: the first argument, else $MODELCHECK_GSHHG."""
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).expanduser()
    path = os.environ.get(GSHHG_ENV, "").strip()
    return Path(path).expanduser() if path else None


def main() -> int:
    path = gshhg_file()
    if path is None or not path.is_file():
        print(f"Give the GSHHG level-1 shapefile (GSHHS_h_L1.shp) as the first argument "
              f"or in ${GSHHG_ENV}; see the README.", file=sys.stderr)
        return 1
    coast = Coast(path)
    metar, ndbc = metar_stations(), ndbc_stations()
    kept = reporting(keep(metar, coast), keep(ndbc, coast))
    taken = {s["id"].upper() for s in metar + ndbc}
    kept += copernicus_new(keep(copernicus_stations(), coast), taken)
    kept.sort(key=sort_key)
    OUT_FILE.write_text(json.dumps({"coast_max_km": COAST_MAX_KM, "stations": kept},
                                   ensure_ascii=False, separators=(",", ":")))
    print(f"METAR {len(metar)}, NDBC {len(ndbc)} -> kept {len(kept)} -> {OUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
