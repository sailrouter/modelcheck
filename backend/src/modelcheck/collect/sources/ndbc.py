"""Buoys and coastal stations from NDBC: wind brought to 10 m, waves,
pressure and temperatures, and each station's anemometer height."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime

from modelcheck import config
from modelcheck.collect.sources import web
from modelcheck.collect.sources.batch import ObsBatch
from modelcheck.engine.catalogue import Station
from modelcheck.storage.store import Observation, ObsValue

# realtime2 columns: quantity -> column index (YY MM DD hh mm WDIR WSPD GST
# WVHT DPD APD MWD PRES ATMP WTMP DEWP ...). APD, the average period, is
# compared with the models' mean wave period.
_NDBC_COLUMNS = {"wave_height": 8, "wave_period": 10, "wave_direction": 11, "pressure": 12,
                 "temperature": 13, "water_temp": 14, "dewpoint": 15}


def height_factor(height_m: float) -> float:
    """Ratio that brings wind measured at `height_m` to the models' 10 m
    (neutral log profile over open sea); 1.0 at 10 m."""
    z0 = config.SEA_ROUGHNESS_M
    return math.log(config.TARGET_HEIGHT_M / z0) / math.log(height_m / z0)


def _ndbc_value(text: str) -> float | None:
    return None if text == config.NDBC_MISSING else float(text)


def _ndbc_time(cols: list[str]) -> int:
    return int(datetime(int(cols[0]), int(cols[1]), int(cols[2]), int(cols[3]), int(cols[4]),
                        tzinfo=UTC).timestamp())


def parse_ndbc_line(station_id: str, line: str, factor: float) -> Observation | None:
    """The wind of one NDBC realtime2 data line, or None (header, no wind).

    Columns: YY MM DD hh mm WDIR WSPD GST ... (UTC, degrees, m/s)."""
    if line.startswith("#"):
        return None
    cols = line.split()
    if len(cols) < 8:
        return None
    wspd = _ndbc_value(cols[6])
    if wspd is None:
        return None
    gust = _ndbc_value(cols[7])
    return Observation(
        station=station_id,
        obs_time=_ndbc_time(cols),
        wspd=round(wspd * config.MS_TO_KN * factor, 1),
        wdir=_ndbc_value(cols[5]),
        gust=round(gust * config.MS_TO_KN * factor, 1) if gust is not None else None,
    )


def ndbc_values(station_id: str, line: str) -> list[ObsValue]:
    """Waves, pressure and temperatures of one NDBC data line."""
    cols = line.split()
    if line.startswith("#") or len(cols) <= max(_NDBC_COLUMNS.values()):
        return []
    when = _ndbc_time(cols)
    out = []
    for var, index in _NDBC_COLUMNS.items():
        value = _ndbc_value(cols[index])
        if value is not None:
            out.append(ObsValue(station_id, when, var, value))
    return out


def _page_text(page: str) -> str:
    return re.sub(r"<[^>]+>", " ", page)


def parse_ndbc_site_elevation(page: str) -> float | None:
    """Height of the station's site above mean sea level, or None."""
    site = re.search(r"Site elevation:\s*([0-9.]+)\s*m", _page_text(page))
    return float(site.group(1)) if site else None


def parse_ndbc_height(page: str) -> float | None:
    """Anemometer height above the sea from an NDBC station page: site
    elevation plus anemometer height above the site, or None."""
    anemometer = re.search(r"Anemometer height:\s*([0-9.]+)\s*m", _page_text(page))
    if anemometer is None:
        return None
    return float(anemometer.group(1)) + (parse_ndbc_site_elevation(page) or 0.0)


def fetch_ndbc_page(station_id: str) -> str:
    """The NDBC station page (site elevation, anemometer height)."""
    return web.get_text(config.NDBC_STATION_PAGE_URL.format(station=station_id))


def fetch_ndbc(s: Station, hours: int, now: int, height_m: float) -> ObsBatch:
    """The station's hourly reports of the last `hours`: wind brought to
    10 m in knots, plus waves, pressure and temperatures. NDBC reports every
    10 min; only one report per hour is kept, so an NDBC hour weighs the
    same as an airport hour (three reports would fall inside the match
    tolerance of one forecast hour otherwise): the :00 wind, and for the
    other quantities the reading nearest the hour."""
    text = web.get_text(config.NDBC_URL.format(station=s.id))
    factor = height_factor(height_m)
    since = now - hours * 3600
    batch = ObsBatch()
    values: list[ObsValue] = []
    for line in text.splitlines():
        wind = parse_ndbc_line(s.id, line, factor)
        if wind is not None and wind.obs_time >= since and wind.obs_time % 3600 == 0:
            batch.wind.append(wind)
        values.extend(v for v in ndbc_values(s.id, line) if v.obs_time >= since)
    batch.values = nearest_to_the_hour(values)
    return batch


def nearest_to_the_hour(values: list[ObsValue]) -> list[ObsValue]:
    """One value per quantity and hour: the reading closest to the full hour
    (within the match tolerance), stamped at that hour. NDBC sends waves at
    changing minutes (:10, :20, :40, :50), rarely at :00."""
    best: dict[tuple[str, int], tuple[int, ObsValue]] = {}
    for v in values:
        hour = (v.obs_time + 1800) // 3600 * 3600
        offset = abs(v.obs_time - hour)
        if offset > config.OBS_MATCH_TOLERANCE_S:
            continue
        key = (v.var, hour)
        if key not in best or offset < best[key][0]:
            best[key] = (offset, ObsValue(v.station, hour, v.var, v.value))
    return [pair[1] for pair in best.values()]
