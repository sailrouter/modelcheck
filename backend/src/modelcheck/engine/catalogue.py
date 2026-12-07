"""Stations and weather models the Model check compares.

Models: the global Open-Meteo models, WeatherNext 3, and the regional
ones whose measured domain
contains a station. Domains are (lat_min, lat_max, lon_min, lon_max) and
were measured against the live API; a regional model is only scored at a
station inside its box, because outside it Open-Meteo answers with nulls.
A model on a rotated or polar grid (Canada's GEM RDPS and HRDPS) also has
`areas`, the measured boxes inside its domain where it really has data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from modelcheck import config
from modelcheck.engine.variables import GROUP_ATMOS, GROUP_SST, GROUP_WAVE, WAVE_HEIGHT, WIND, variable

if TYPE_CHECKING:
    from pathlib import Path

Domain = tuple[float, float, float, float]

ENDPOINT_FORECAST = "forecast"
ENDPOINT_ENSEMBLE = "ensemble"
ENDPOINT_MARINE = "marine"


SOURCE_METAR = "metar"
SOURCE_NDBC = "ndbc"
SOURCE_COPERNICUS = "copernicus"
# Sources that measure waves and water temperature as well.
MARINE_SOURCES = frozenset({SOURCE_NDBC, SOURCE_COPERNICUS})

KIND_AIRPORT = "airport"
KIND_BUOY = "buoy"
KIND_FIXED = "fixed"
KIND_OILRIG = "oilrig"
# A Copernicus moored platform: a buoy or a fixed offshore platform (the
# index does not tell them apart).
KIND_MOORED = "moored"

REGION_ADRIATIC = "Adriatic"
REGION_CARIBBEAN = "Caribbean"
REGION_OTHER = "Other waters"

# Map scale (degrees either side of the station): a coastal station needs
# the coastline close up, a buoy in open water a wider view to show land.
MAP_SPAN_COAST_DEG = 0.06
MAP_SPAN_BUOY_DEG = 1.0


@dataclass(frozen=True)
class Station:
    """A place where wind is measured, close to or on the sea.

    `height_m` is the anemometer height above ground or sea; readings are
    raised to config.TARGET_HEIGHT_M when it differs (buoys, platforms).
    For NDBC stations the real height is read from their station page
    when the station is first tracked (store.station_heights)."""

    id: str
    name: str
    lat: float
    lon: float
    source: str
    note: str
    region: str = REGION_ADRIATIC
    height_m: float = config.METAR_ANEMOMETER_HEIGHT_M
    map_half_span_deg: float = MAP_SPAN_COAST_DEG
    kind: str = KIND_AIRPORT
    coast_km: float = 0.0
    # Height of the site above sea level (None when unknown; NDBC fixed
    # stations and platforms get theirs from the station page when tracked).
    elevation_m: float | None = None
    country: str = ""  # ISO 3166 code (METAR); the page writes the name out
    operator: str = ""  # who runs an NDBC station or Copernicus platform
    # Copernicus: the platform's daily file name without the day (GL_TS_MO_6100218).
    file_stem: str = ""
    # False for a Copernicus platform that measures waves but no wind.
    has_wind: bool = True


@dataclass(frozen=True)
class Model:
    """One forecast model as Open-Meteo serves it."""

    id: str
    label: str
    om_model: str
    endpoint: str
    max_lead_h: int
    domain: Domain | None
    in_previous_runs: bool
    resolution_km: float
    # Which quantities it forecasts (variables.GROUP_*): the atmospheric
    # models wind, gusts, pressure and temperature; wave models waves; the
    # sea-temperature model the water temperature.
    group: str = GROUP_ATMOS
    # For a model whose area is not a rectangle (a rotated or polar grid):
    # the measured boxes where it has data, all inside `domain`. Empty: the
    # whole of `domain`.
    areas: tuple[Domain, ...] = ()


_M, _N = SOURCE_METAR, SOURCE_NDBC
_CARIB = REGION_CARIBBEAN
# Hand-picked stations with checked notes; they override the generated
# worldwide list (stations_world.json) and are kept even where its coast
# filter would drop them (Pula lies 3 km inland). NDBC buoy positions and
# anemometer heights from their station pages, read 2026-12-04.
CURATED: tuple[Station, ...] = (
    Station("LDRI", "Rijeka airport (Krk)", 45.218, 14.573, _M,
            "On Krk, a few hundred metres from the sea; open to the bora."),
    Station("LDSP", "Split airport", 43.539, 16.301, _M,
            "Kaštela bay, about 1 km from the sea."),
    Station("LDPL", "Pula airport", 44.894, 13.922, _M,
            "Southern Istria, about 3 km from the sea.", coast_km=3.0, elevation_m=63.0,
            country="HR"),
    Station("42058", "Buoy, central Caribbean", 14.114, -75.949, _N,
            "NOAA buoy in open water between Jamaica and Colombia; anemometer 4.1 m, "
            "raised to 10 m.", _CARIB, 4.1, MAP_SPAN_BUOY_DEG, KIND_BUOY),
    Station("42060", "Buoy, eastern Caribbean", 16.428, -63.210, _N,
            "NOAA buoy west of Guadeloupe and Montserrat; anemometer 4.1 m, raised to 10 m.",
            _CARIB, 4.1, MAP_SPAN_BUOY_DEG, KIND_BUOY),
    Station("41053", "Buoy, San Juan", 18.474, -66.099, _N,
            "CARICOOS buoy just off San Juan, Puerto Rico; anemometer 4 m, raised to 10 m.",
            _CARIB, 4.0, MAP_SPAN_BUOY_DEG, KIND_BUOY),
    Station("42085", "Buoy, south of Ponce", 17.870, -66.537, _N,
            "CARICOOS buoy off the south coast of Puerto Rico; anemometer 4 m, raised to 10 m.",
            _CARIB, 4.0, MAP_SPAN_BUOY_DEG, KIND_BUOY),
    Station("41056", "Buoy, Vieques passage", 18.261, -65.464, _N,
            "CARICOOS buoy between Puerto Rico and Vieques; anemometer 4 m, raised to 10 m.",
            _CARIB, 4.0, MAP_SPAN_BUOY_DEG, KIND_BUOY),
    Station("TNCM", "St Maarten airport", 18.041, -63.109, _M,
            "Princess Juliana, on the beach of Simpson Bay.", _CARIB),
    Station("TAPA", "Antigua airport", 17.135, -61.797, _M,
            "V.C. Bird, northeast Antigua, about 1 km from the windward coast.", _CARIB),
    Station("TFFR", "Guadeloupe airport", 16.265, -61.532, _M,
            "Pointe-à-Pitre, by the mangroves of the Petit Cul-de-Sac Marin.", _CARIB),
    Station("TLPL", "St Lucia airport (Hewanorra)", 13.743, -60.948, _M,
            "Southern tip of St Lucia, open to the trade wind from the Atlantic side.", _CARIB),
    Station("TBPB", "Barbados airport", 13.075, -59.492, _M,
            "Southeast Barbados, close to the windward coast.", _CARIB),
    Station("TGPY", "Grenada airport", 12.006, -61.797, _M,
            "Point Salines, the southwest tip of Grenada, by the sea.", _CARIB),
)

_F = ENDPOINT_FORECAST
_MAR = ENDPOINT_MARINE
# The Canadian regional models cover no rectangle. Measured against the live
# Previous Runs API on 2026-12-07 (every corner of every box answers with
# data): HRDPS on a 5-degree band of longitudes, each box no wider than the
# data at both of its edges; RDPS limited to North America and the Caribbean
# (it also reaches parts of Europe and the Pacific, where other models are
# compared).
_HRDPS_AREAS: tuple[Domain, ...] = (
    (60.0, 68.0, -145.0, -140.0), (54.0, 68.0, -140.0, -135.0), (44.0, 68.0, -135.0, -130.0),
    (42.0, 70.0, -130.0, -100.0), (42.0, 68.0, -100.0, -95.0), (40.0, 68.0, -95.0, -85.0),
    (38.0, 66.0, -85.0, -80.0), (36.0, 66.0, -80.0, -75.0), (34.0, 64.0, -75.0, -70.0),
    (30.0, 62.0, -70.0, -65.0), (36.0, 60.0, -65.0, -60.0), (40.0, 58.0, -60.0, -55.0),
    (44.0, 54.0, -55.0, -50.0), (46.0, 50.0, -50.0, -45.0),
)
_RDPS_AREAS: tuple[Domain, ...] = ((10.0, 30.0, -130.0, -55.0), (30.0, 80.0, -160.0, -35.0))
# max_lead_h is each model's own horizon (SailRouter's max_forecast_hours);
# leads beyond config.LEAD_DAYS are not compared anyway. resolution_km is
# the grid spacing as served (the chat explains results with it).
MODELS: tuple[Model, ...] = (
    Model("om_ecmwf", "ECMWF IFS", "ecmwf_ifs025", _F, 360, None, True, 25.0),
    Model("om_aifs", "ECMWF AIFS", "ecmwf_aifs025_single", _F, 360, None, True, 25.0),
    Model("om_gfs", "GFS", "gfs_global", _F, 384, None, True, 25.0),
    Model("om_icon", "ICON global", "icon_global", _F, 180, None, True, 11.0),
    Model("om_ukmo", "UKMO global", "ukmo_global_deterministic_10km", _F, 168, None, True, 10.0),
    Model("om_gem", "GEM global", "gem_global", _F, 240, None, True, 15.0),
    Model(
        "om_weathernext3", "WeatherNext 3", "google_weathernext3_ensemble_mean",
        ENDPOINT_ENSEMBLE, 360, None, False, 10.0,
    ),
    # ALADIN itself runs 72 h; Open-Meteo's "seamless" feed splices ECMWF
    # in after that, so the horizon stops where the data is still ALADIN.
    Model("om_aladin_ce", "ALADIN (CHMI)", "chmi_aladin_seamless", _F, 72,
          (40.0, 56.0, 1.0, 29.5), True, 2.3),
    Model("om_icon2i", "ICON-2I", "italia_meteo_arpae_icon_2i", _F, 60,
          (34.0, 48.0, 3.0, 22.0), True, 2.2),
    Model("om_iconeu", "ICON-EU", "icon_eu", _F, 120, (31.0, 70.0, -21.0, 45.0), True, 7.0),
    Model("om_icond2", "ICON-D2", "icon_d2", _F, 48, (44.0, 57.0, 0.0, 17.0), True, 2.0),
    Model("om_iconch2", "ICON-CH2", "meteoswiss_icon_ch2", _F, 120,
          (43.0, 49.0, 2.0, 16.0), True, 2.0),
    Model("om_aromeat", "AROME Austria", "geosphere_arome_austria", _F, 60,
          (43.0, 51.0, 6.0, 22.0), True, 2.5),
    Model("om_arpege", "ARPEGE Europe", "meteofrance_arpege_europe", _F, 96,
          (21.0, 72.0, -31.0, 41.0), True, 11.0),
    Model("om_harmonie_nl", "HARMONIE (KNMI)", "knmi_harmonie_arome_europe", _F, 60,
          (44.0, 68.0, -18.0, 15.0), True, 5.5),
    Model("om_harmonie_dk", "HARMONIE (DMI)", "dmi_harmonie_arome_europe", _F, 60,
          (44.0, 68.0, -18.0, 18.0), True, 2.0),
    # Canada's regional models (ECCC): RDPS runs 84 h, HRDPS 48 h.
    Model("om_gem_rdps", "GEM RDPS", "gem_regional", _F, 84, (10.0, 80.0, -160.0, -35.0), True, 10.0,
          areas=_RDPS_AREAS),
    Model("om_gem_hrdps", "GEM HRDPS", "gem_hrdps_continental", _F, 48, (30.0, 70.0, -145.0, -45.0), True,
          2.5, areas=_HRDPS_AREAS),
    # --- Wave models (Open-Meteo Marine; all in Previous Runs, checked 2026-12-04).
    # Peak period only comes from ECMWF, so the mean period is compared.
    Model("wm_ecmwf_wam", "ECMWF WAM", "ecmwf_wam", _MAR, 360, None, True, 9.0, GROUP_WAVE),
    Model("wm_ecmwf_wam025", "ECMWF WAM 0.25", "ecmwf_wam025", _MAR, 360, None, True, 25.0,
          GROUP_WAVE),
    Model("wm_mfwam", "MFWAM (Météo-France)", "meteofrance_wave", _MAR, 240, None, True, 8.0,
          GROUP_WAVE),
    Model("wm_gfswave025", "GFS-Wave 0.25", "ncep_gfswave025", _MAR, 384, None, True, 25.0,
          GROUP_WAVE),
    # Open-Meteo: 52.5 N to 15 S.
    Model("wm_gfswave016", "GFS-Wave 0.16", "ncep_gfswave016", _MAR, 384,
          (-15.0, 52.5, -180.0, 180.0), True, 16.0, GROUP_WAVE),
    Model("wm_gwam", "GWAM (DWD)", "gwam", _MAR, 174, None, True, 25.0, GROUP_WAVE),
    # Europe only; the box is approximate (Open-Meteo answers nulls outside).
    Model("wm_ewam", "EWAM (DWD)", "ewam", _MAR, 78, (30.0, 66.0, -10.5, 42.0), True, 5.0,
          GROUP_WAVE),
    # --- Sea surface temperature (Open-Meteo Marine; Météo-France, one model).
    Model("sm_meteofrance", "Météo-France SST", "meteofrance_currents", _MAR, 240, None, True, 8.0,
          GROUP_SST),
)


# --- The worldwide list -------------------------------------------------------

# Sea areas as (name, (lat_min, lat_max, lon_min, lon_max)); the first box
# containing a station names it. Shown in the station's facts and given to
# the chat as context; anything outside is REGION_OTHER.
REGIONS: tuple[tuple[str, Domain], ...] = (
    (REGION_ADRIATIC, (39.8, 46.0, 12.0, 20.2)),
    ("Mediterranean", (30.0, 46.5, -6.0, 36.5)),
    ("Black Sea", (40.5, 47.5, 27.0, 42.0)),
    ("Baltic", (53.5, 66.0, 9.5, 30.5)),
    ("North Sea", (51.0, 62.0, -4.0, 9.5)),
    ("Atlantic Europe", (35.0, 62.0, -25.0, -4.0)),
    ("Atlantic islands", (14.0, 42.0, -32.0, -12.0)),
    ("Gulf of Mexico", (18.0, 31.0, -98.0, -81.0)),
    (REGION_CARIBBEAN, (8.0, 27.0, -88.0, -59.0)),
    ("North America east", (25.0, 50.0, -82.0, -50.0)),
    ("North America west", (30.0, 50.0, -130.0, -115.0)),
    ("Alaska", (50.0, 72.0, -180.0, -129.0)),
    ("Hawaii", (17.0, 24.0, -162.0, -152.0)),
    ("Red Sea", (12.0, 30.0, 32.0, 44.0)),
    ("Indian Ocean", (-40.0, 30.0, 44.0, 100.0)),
    ("Southeast Asia", (-11.0, 25.0, 95.0, 135.0)),
    ("East Asia", (20.0, 46.0, 115.0, 150.0)),
    ("Australia and New Zealand", (-48.0, -10.0, 110.0, 180.0)),
    ("South Pacific", (-30.0, 0.0, -180.0, -130.0)),
    ("South America", (-56.0, 13.0, -82.0, -34.0)),
    ("Africa", (-36.0, 37.0, -26.0, 52.0)),
)

# Default anemometer height until the real one is known: buoys about 4 m,
# airports 10 m; fixed stations and platforms vary, read when tracked
# (Copernicus files carry it with every measurement).
DEFAULT_HEIGHT_M = {KIND_BUOY: 4.0, KIND_MOORED: 4.0}
OFFSHORE_KINDS = (KIND_BUOY, KIND_OILRIG, KIND_MOORED)
GENERATED_NOTE = {
    KIND_AIRPORT: "Airport, {km} km from the sea.",
    KIND_BUOY: "Moored buoy at sea ({owner}).",
    KIND_FIXED: "Coastal station ({owner}), {km} km from the sea.",
    KIND_OILRIG: "Offshore platform ({owner}).",
    KIND_MOORED: "Moored buoy or platform at sea ({owner}); data from Copernicus Marine.",
}


def region_of(lat: float, lon: float) -> str:
    for name, (lat_min, lat_max, lon_min, lon_max) in REGIONS:
        if lat_min <= lat <= lat_max and lon_min <= lon <= lon_max:
            return name
    return REGION_OTHER


def _from_world(row: dict[str, object]) -> Station:
    """One entry of stations_world.json as a Station."""
    kind = str(row["kind"])
    lat, lon = float(row["lat"]), float(row["lon"])  # type: ignore[arg-type]
    coast_km = float(row.get("coast_km", 0.0))  # type: ignore[arg-type]
    operator = str(row.get("operator") or "")
    note = GENERATED_NOTE.get(kind, GENERATED_NOTE[KIND_FIXED]).format(
        km=f"{coast_km:.1f}", owner=operator or "NDBC")
    elevation = row.get("elevation_m")
    return Station(
        str(row["id"]), str(row["name"]), lat, lon, str(row["source"]), note,
        region_of(lat, lon), DEFAULT_HEIGHT_M.get(kind, config.METAR_ANEMOMETER_HEIGHT_M),
        MAP_SPAN_BUOY_DEG if kind in OFFSHORE_KINDS else MAP_SPAN_COAST_DEG, kind, coast_km,
        float(elevation) if elevation is not None else None,  # type: ignore[arg-type]
        str(row.get("country") or ""), operator,
        str(row.get("file") or ""), bool(row.get("wind", True)),
    )


def load_stations(path: Path) -> tuple[Station, ...]:
    """The generated list with the curated stations laid over it."""
    world: dict[str, Station] = {}
    if path.exists():
        for row in json.loads(path.read_text())["stations"]:
            s = _from_world(row)
            world[s.id] = s
    for c in CURATED:
        # Curated text wins; facts the curated entry does not carry come from the world list.
        w = world.get(c.id)
        if w is None:
            world[c.id] = c
            continue
        world[c.id] = replace(c, coast_km=w.coast_km, elevation_m=w.elevation_m,
                              country=w.country, operator=w.operator)
    return tuple(sorted(world.values(), key=_station_sort_key))


def _station_sort_key(s: Station) -> tuple[str, str]:
    return (s.region, s.name)


STATIONS: tuple[Station, ...] = load_stations(config.STATIONS_FILE)
_BY_ID: dict[str, Station] = {s.id: s for s in STATIONS}


def station(station_id: str) -> Station | None:
    """The station with this id, or None."""
    return _BY_ID.get(station_id)


def in_box(box: Domain, s: Station) -> bool:
    lat_min, lat_max, lon_min, lon_max = box
    return lat_min <= s.lat <= lat_max and lon_min <= s.lon <= lon_max


def covers(model: Model, s: Station) -> bool:
    """True when the model has data at the station's position: inside its
    domain and, where it has measured areas, inside one of them."""
    if model.domain is None:
        return True
    if not in_box(model.domain, s):
        return False
    return not model.areas or any(in_box(area, s) for area in model.areas)


def models_for(s: Station, variable_id: str = "wind") -> list[Model]:
    """Every model that forecasts the quantity and covers the station, in
    catalogue order."""
    v = variable(variable_id)
    group = v.group if v else GROUP_ATMOS
    return [m for m in MODELS if m.group == group and covers(m, s)]


def measures_marine(s: Station) -> bool:
    """True for buoys and platforms, which measure waves and water temperature."""
    return s.source in MARINE_SOURCES


def primary_variable(s: Station) -> str:
    """The quantity every station of its kind has: wind, or the wave height
    for a platform without an anemometer."""
    return WIND if s.has_wind else WAVE_HEIGHT


def marine_models_for(s: Station) -> list[Model]:
    """The wave and sea-temperature models covering the station."""
    return [m for m in MODELS if m.group in (GROUP_WAVE, GROUP_SST) and covers(m, s)]


def model(model_id: str) -> Model | None:
    """The model with this id, or None."""
    for m in MODELS:
        if m.id == model_id:
            return m
    return None
