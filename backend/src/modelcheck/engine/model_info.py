"""What the page tells about each model when the mouse rests on it.

Two parts: who runs the model and what kind it is (fixed, below), and where
Open-Meteo reads it for one station (the model's grid cell, fetched once
per station and model and kept in store.model_cells). The grid cell matters:
a 25 km model is read at the centre of a cell that can lie 15-20 km from
the station, over open water or inland.

The elevation Open-Meteo reports is the station's own terrain height (a
90 m elevation model), the same for every model; Open-Meteo corrects the
temperature to it. The model's own terrain height is not available.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from modelcheck import config


@dataclass(frozen=True)
class ModelInfo:
    """Codes; the page writes them out from its locale files
    (provider.<code>, modelKind.<code>)."""

    provider: str
    kind: str


_GLOBAL = "global"
_REGIONAL = "regional"
_EUROPE = "regional_europe"
_WAVE = "wave_global"

MODEL_INFO: dict[str, ModelInfo] = {
    "om_ecmwf": ModelInfo("ecmwf", _GLOBAL),
    "om_aifs": ModelInfo("ecmwf", "ai_global"),
    "om_gfs": ModelInfo("ncep", _GLOBAL),
    "om_icon": ModelInfo("dwd", _GLOBAL),
    "om_ukmo": ModelInfo("metoffice", _GLOBAL),
    "om_gem": ModelInfo("eccc", _GLOBAL),
    "om_weathernext3": ModelInfo("deepmind", "ai_ensemble_mean"),
    "om_aladin_ce": ModelInfo("chmi", _REGIONAL),
    "om_icon2i": ModelInfo("italiameteo", _REGIONAL),
    "om_iconeu": ModelInfo("dwd", _EUROPE),
    "om_icond2": ModelInfo("dwd", _REGIONAL),
    "om_iconch2": ModelInfo("meteoswiss", _REGIONAL),
    "om_aromeat": ModelInfo("geosphere", _REGIONAL),
    "om_arpege": ModelInfo("meteofrance", _EUROPE),
    "om_harmonie_nl": ModelInfo("knmi", _REGIONAL),
    "om_harmonie_dk": ModelInfo("dmi", _REGIONAL),
    "om_gem_rdps": ModelInfo("eccc", _REGIONAL),
    "om_gem_hrdps": ModelInfo("eccc", _REGIONAL),
    "wm_ecmwf_wam": ModelInfo("ecmwf", _WAVE),
    "wm_ecmwf_wam025": ModelInfo("ecmwf", "wave_global_coarse"),
    "wm_mfwam": ModelInfo("meteofrance", _WAVE),
    "wm_gfswave025": ModelInfo("ncep", _WAVE),
    "wm_gfswave016": ModelInfo("ncep", "wave_global_fine"),
    "wm_gwam": ModelInfo("dwd", _WAVE),
    "wm_ewam": ModelInfo("dwd", "wave_regional"),
    "sm_meteofrance": ModelInfo("meteofrance", "ocean_sst"),
}

# Compass points for the direction from the station to a grid cell.
_COMPASS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")
# Degrees each compass point covers (22.5 for 16 points).
_POINT_DEG = 360.0 / len(_COMPASS)


def info_for(model_id: str) -> ModelInfo | None:
    return MODEL_INFO.get(model_id)


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * config.EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def compass(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Compass point (of 16) from the first position to the second: each
    covers _POINT_DEG centred on its direction."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    bearing = math.degrees(math.atan2(x, y)) % 360.0
    return _COMPASS[int((bearing + _POINT_DEG / 2) // _POINT_DEG) % len(_COMPASS)]
