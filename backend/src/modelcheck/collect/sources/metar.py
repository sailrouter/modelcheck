"""Airport reports (METAR) from aviationweather.gov: wind, pressure,
temperature and dew point."""

from __future__ import annotations

from typing import Any

from modelcheck import config
from modelcheck.collect.sources import web
from modelcheck.collect.sources.batch import ObsBatch
from modelcheck.storage.store import Observation, ObsValue

# Quantity -> JSON field. Sea-level pressure where the station gives it (US),
# else QNH, which is close at the low coastal airports.
_METAR_FIELDS = {"temperature": ("temp",), "dewpoint": ("dewp",), "pressure": ("slp", "altim")}


def parse_metar(item: dict[str, Any]) -> Observation | None:
    """One aviationweather.gov JSON report, or None without a wind speed.

    A variable direction ("VRB") has no direction; calm is 0 kn.
    """
    wspd = item.get("wspd")
    obs_time = item.get("obsTime")
    if wspd is None or obs_time is None:
        return None
    wdir = item.get("wdir")
    gust = item.get("wgst")
    return Observation(
        station=str(item["icaoId"]),
        obs_time=int(obs_time),
        wspd=float(wspd),
        wdir=float(wdir) if isinstance(wdir, int | float) else None,
        gust=float(gust) if gust is not None else None,
    )


def metar_values(item: dict[str, Any]) -> list[ObsValue]:
    """Air pressure, temperature and dew point of one METAR report."""
    obs_time = item.get("obsTime")
    if obs_time is None:
        return []
    out = []
    for var, keys in _METAR_FIELDS.items():
        value = next((item[k] for k in keys if isinstance(item.get(k), int | float)), None)
        if value is not None:
            out.append(ObsValue(str(item["icaoId"]), int(obs_time), var, float(value)))
    return out


def fetch_metar(station_ids: list[str], hours: int) -> ObsBatch:
    """Reports of the last `hours`, one request per station: an answer
    stops at 400 reports, a week of three stations does not fit in one."""
    batch = ObsBatch()
    for station_id in station_ids:
        raw = web.get_json(
            config.METAR_URL, {"ids": station_id, "format": "json", "hours": str(hours)}
        )
        for item in raw or []:
            wind = parse_metar(item)
            if wind is not None:
                batch.wind.append(wind)
            batch.values.extend(metar_values(item))
    return batch
