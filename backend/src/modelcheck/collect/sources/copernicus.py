"""Moored buoys and platforms worldwide from Copernicus Marine (In Situ TAC,
global near-real-time product): one NetCDF file per platform and UTC day,
with wind, waves, pressure and temperatures, each value with a quality flag
and the depth (negative: height above the sea) it was measured at.

Generated using E.U. Copernicus Marine Service Information.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import netCDF4
import numpy as np

from modelcheck import config
from modelcheck.collect.sources import web
from modelcheck.collect.sources.batch import ObsBatch
from modelcheck.collect.sources.hourly import height_factor, nearest_hours, nearest_to_the_hour
from modelcheck.engine.catalogue import Station
from modelcheck.storage.store import Observation, ObsValue

# Copernicus parameter codes of each quantity, the preferred one first. The
# models' wave period is a mean period, so peak periods (VTPK) are left out.
_CODES: dict[str, tuple[str, ...]] = {
    "wave_height": ("VHM0", "VAVH", "VGHS"),
    "wave_period": ("VTM02", "VTZA", "VGTA"),
    "wave_direction": ("VMDR", "VDIR"),
    "pressure": ("ATMS", "ATMP"),
    "temperature": ("DRYT",),
    "dewpoint": ("DEWT",),
    "water_temp": ("TEMP",),
}
_SPEED, _DIRECTION, _GUST = "WSPD", "WDIR", "GSPD"
_DEPTH, _TIME, _QC_SUFFIX = "DEPH", "TIME", "_QC"
_SPEED_UNITS = ("m s-1", "m/s")
_DAY_FORMAT = "%Y%m%d"
# Per time step: (value, depth in m, negative above the sea).
Readings = dict[int, tuple[float, float]]


def _grid(ds: netCDF4.Dataset, name: str, fill: float) -> np.ndarray:
    """A variable as a (time, depth) array of floats, `fill` where it is empty."""
    data = np.ma.filled(np.ma.asarray(ds.variables[name][:], dtype=float), fill)
    return data.reshape(len(data), -1)


def _depths(ds: netCDF4.Dataset, shape: tuple[int, ...]) -> np.ndarray:
    """The depth of every value of a (time, depth) grid; files give one depth
    per level (DEPTH) or one per time step and level (TIME, DEPTH)."""
    if _DEPTH not in ds.variables:
        return np.zeros(shape)
    return np.broadcast_to(np.ma.filled(np.ma.asarray(ds.variables[_DEPTH][:], dtype=float), np.nan), shape)


def good_readings(ds: netCDF4.Dataset, code: str) -> Readings:
    """The values of one parameter that passed the quality check: per time
    step the one measured closest to the sea surface."""
    if code not in ds.variables or code + _QC_SUFFIX not in ds.variables:
        return {}
    values = _grid(ds, code, np.nan)
    good = np.isin(_grid(ds, code + _QC_SUFFIX, 0.0), config.COPERNICUS_GOOD_QC) & np.isfinite(values)
    depth = _depths(ds, values.shape)
    out: Readings = {}
    for t in range(values.shape[0]):
        levels = np.flatnonzero(good[t])
        if levels.size:
            best = levels[np.argmin(np.abs(np.nan_to_num(depth[t, levels], nan=np.inf)))]
            out[t] = (round(float(values[t, best]), config.COPERNICUS_DECIMALS), float(depth[t, best]))
    return out


def file_times(ds: netCDF4.Dataset) -> list[int]:
    """The time steps as UNIX seconds."""
    var = ds.variables[_TIME]
    if var.units != config.COPERNICUS_TIME_UNITS:
        raise ValueError(f"unexpected time units {var.units!r}")
    return [config.COPERNICUS_EPOCH_S + round(float(d) * 86400) for d in np.ma.filled(var[:], np.nan)]


def _anemometer_height(speed: Readings) -> float | None:
    """Height above the sea of the wind measurements (depth is negative above it)."""
    for _value, depth in speed.values():
        if np.isfinite(depth) and depth < 0:
            return -depth
    return None


def wind_of(ds: netCDF4.Dataset, station_id: str, times: list[int], default_height_m: float) -> ObsBatch:
    """Wind in knots at 10 m, one reading per full hour, and the anemometer height."""
    speed = good_readings(ds, _SPEED)
    if not speed:
        return ObsBatch()
    if ds.variables[_SPEED].units not in _SPEED_UNITS:
        raise ValueError(f"unexpected wind units {ds.variables[_SPEED].units!r}")
    height = _anemometer_height(speed)
    to_knots = config.MS_TO_KN * height_factor(height or default_height_m)
    direction, gust = good_readings(ds, _DIRECTION), good_readings(ds, _GUST)
    steps = sorted(speed)
    wind = []
    for hour, i in nearest_hours([times[t] for t in steps]).items():
        t = steps[i]
        gust_kn = round(gust[t][0] * to_knots, 1) if t in gust else None
        wind.append(Observation(station_id, hour, round(speed[t][0] * to_knots, 1),
                                round(direction[t][0]) if t in direction else None, gust_kn))
    return ObsBatch(wind=wind, height_m=height)


def values_of(ds: netCDF4.Dataset, station_id: str, times: list[int]) -> list[ObsValue]:
    """Waves, pressure and temperatures: per quantity the first code with
    good values, one reading per full hour."""
    out: list[ObsValue] = []
    for var, codes in _CODES.items():
        for code in codes:
            readings = good_readings(ds, code)
            if readings:
                out.extend(ObsValue(station_id, times[t], var, value) for t, (value, _d) in readings.items())
                break
    return nearest_to_the_hour(out)


def parse_file(station_id: str, data: bytes, default_height_m: float) -> ObsBatch:
    """Everything one daily file holds."""
    with netCDF4.Dataset("copernicus.nc", memory=data) as ds:
        times = file_times(ds)
        batch = wind_of(ds, station_id, times, default_height_m)
        batch.values = values_of(ds, station_id, times)
    return batch


def days_between(since: int, until: int) -> list[str]:
    """The UTC days (YYYYMMDD) from `since` to `until`, both included."""
    day = datetime.fromtimestamp(since, UTC).date()
    last = datetime.fromtimestamp(until, UTC).date()
    out = []
    while day <= last:
        out.append(day.strftime(_DAY_FORMAT))
        day += timedelta(days=1)
    return out


def fetch_copernicus(s: Station, hours: int, now: int, height_m: float) -> ObsBatch:
    """The platform's measurements of the last `hours`, never fewer than
    COPERNICUS_RECENT_HOURS (data arrives up to a day late). A day without
    a file is skipped."""
    since = now - max(hours, config.COPERNICUS_RECENT_HOURS) * 3600
    batch = ObsBatch()
    for day in days_between(since, now):
        data = web.get_file(config.COPERNICUS_FILE_URL.format(day=day, stem=s.file_stem))
        if data is not None:
            batch.extend(parse_file(s.id, data, height_m))
    batch.wind = [o for o in batch.wind if o.obs_time >= since]
    batch.values = [v for v in batch.values if v.obs_time >= since]
    return batch
