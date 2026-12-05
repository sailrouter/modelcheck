"""Fetching observations (METAR, NDBC) and forecasts (Open-Meteo).

Wind is asked for in knots, everything in UNIX time, so no unit or
timezone conversion happens anywhere else. Open-Meteo suffixes each hourly
key with the model id when several models are requested at once, and
leaves the suffix off for a single model; `_series` handles both.

Besides the wind (store.Observation / store.Forecast) every fetch brings
the generic quantities of variables.py (store.ObsValue / store.FcValue):
air pressure, temperature and dew point with the atmospheric models;
waves and water temperature from the Marine API.
"""

from __future__ import annotations

import http.client
import json
import logging
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import config
import variables
from catalogue import ENDPOINT_ENSEMBLE, ENDPOINT_MARINE, Model, Station
from store import FcValue, Forecast, Observation, ObsValue

logger = logging.getLogger("modelcheck")

_WIND_HOURLY = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
_ATMOS_HOURLY = _WIND_HOURLY + tuple(v.om_name for v in variables.ATMOS_EXTRA)
_MARINE_HOURLY = tuple(v.om_name for v in variables.MARINE)
SOURCE_ARCHIVE = "archive"
SOURCE_PREVIOUS = "previous_runs"

# METAR: quantity -> JSON field. Sea-level pressure where the station gives
# it (US), else QNH, which is close at the low coastal airports.
_METAR_FIELDS = {"temperature": ("temp",), "dewpoint": ("dewp",), "pressure": ("slp", "altim")}
# NDBC realtime2 columns: quantity -> column index (YY MM DD hh mm WDIR WSPD
# GST WVHT DPD APD MWD PRES ATMP WTMP DEWP ...). APD, the average period, is
# compared with the models' mean wave period.
_NDBC_COLUMNS = {"wave_height": 8, "wave_period": 10, "wave_direction": 11, "pressure": 12,
                 "temperature": 13, "water_temp": 14, "dewpoint": 15}


@dataclass
class ObsBatch:
    """Measured wind plus the other measured quantities of one fetch."""

    wind: list[Observation] = field(default_factory=list)
    values: list[ObsValue] = field(default_factory=list)

    def extend(self, other: ObsBatch) -> None:
        self.wind.extend(other.wind)
        self.values.extend(other.values)


@dataclass
class FcBatch:
    """Wind forecasts plus the forecasts of the other quantities."""

    wind: list[Forecast] = field(default_factory=list)
    values: list[FcValue] = field(default_factory=list)

    def extend(self, other: FcBatch) -> None:
        self.wind.extend(other.wind)
        self.values.extend(other.values)


def get_json(url: str, params: dict[str, str], timeout: float = config.HTTP_TIMEOUT_S) -> Any:
    """GET `url?params` and decode the JSON answer; None for an empty body
    (aviationweather.gov answers a station without reports with nothing at all).
    A transfer that breaks off or a busy server (is_transient) is tried
    again, up to HTTP_TRIES times in all."""
    full = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(full, headers={"User-Agent": config.HTTP_USER_AGENT})
    for attempt in range(1, config.HTTP_TRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                data = resp.read()
            return json.loads(data) if data.strip() else None
        except Exception as exc:
            if attempt == config.HTTP_TRIES or not is_transient(exc):
                raise
            logger.warning("%s: %s, try %d of %d", url, type(exc).__name__, attempt + 1, config.HTTP_TRIES)
            time.sleep(config.HTTP_RETRY_PAUSE_S * attempt)
    raise AssertionError("unreachable")  # the loop returns or raises


def is_transient(exc: Exception) -> bool:
    """A failure worth trying again: the connection dropped or the answer was
    cut short, or the server said it is busy (HTTP_RETRY_STATUSES). A timeout
    is not retried: the long Previous Runs requests would wait minutes."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in config.HTTP_RETRY_STATUSES
    return isinstance(exc, (http.client.IncompleteRead, http.client.RemoteDisconnected, ConnectionResetError))


def om_get(url: str, params: dict[str, str], timeout: float = config.HTTP_TIMEOUT_S) -> Any:
    """GET an Open-Meteo endpoint; with a subscription key the request goes
    to its customer host (`customer-<host>`) with the key attached."""
    key = config.OPEN_METEO_API_KEY
    if not key:
        return get_json(url, params, timeout)
    customer = url.replace("https://", "https://customer-", 1)
    return get_json(customer, params | {"apikey": key}, timeout)


# --- METAR ---------------------------------------------------------------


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
        raw = get_json(
            config.METAR_URL, {"ids": station_id, "format": "json", "hours": str(hours)}
        )
        for item in raw or []:
            wind = parse_metar(item)
            if wind is not None:
                batch.wind.append(wind)
            batch.values.extend(metar_values(item))
    return batch


# --- NDBC ------------------------------------------------------------------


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


def _get_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": config.HTTP_USER_AGENT})
    with urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT_S) as resp:  # noqa: S310
        return resp.read().decode("utf-8", errors="replace")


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
    return _get_text(config.NDBC_STATION_PAGE_URL.format(station=station_id))


def fetch_ndbc(s: Station, hours: int, now: int, height_m: float) -> ObsBatch:
    """The station's hourly reports of the last `hours`: wind brought to
    10 m in knots, plus waves, pressure and temperatures. NDBC reports every
    10 min; only one report per hour is kept, so an NDBC hour weighs the
    same as an airport hour (three reports would fall inside the match
    tolerance of one forecast hour otherwise): the :00 wind, and for the
    other quantities the reading nearest the hour."""
    text = _get_text(config.NDBC_URL.format(station=s.id))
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


# --- Open-Meteo: reading answers ---------------------------------------------


def _series(hourly: dict[str, Any], name: str, om_model: str, single: bool) -> list[Any]:
    values = hourly.get(f"{name}_{om_model}")
    if values is None and single:
        values = hourly.get(name)
    return values if values is not None else []


def _value(values: list[Any], i: int) -> float | None:
    v = values[i] if i < len(values) else None
    return float(v) if v is not None else None


def forecasts_from_answer(
    answer: dict[str, Any], s: Station, models: list[Model], issued: int
) -> list[Forecast]:
    """Future wind hours of each model, up to its own horizon, from one answer."""
    hourly: dict[str, Any] = answer.get("hourly", {})
    times: list[int] = hourly.get("time", [])
    out: list[Forecast] = []
    single = len(models) == 1
    for m in models:
        cols = [_series(hourly, name, m.om_model, single) for name in _WIND_HOURLY]
        for i, valid in enumerate(times):
            lead_h = (valid - issued) / 3600
            wspd = _value(cols[0], i)
            if wspd is None or lead_h <= 0 or lead_h > m.max_lead_h:
                continue
            out.append(
                Forecast(s.id, m.id, issued, valid, lead_h, wspd,
                         _value(cols[1], i), _value(cols[2], i), SOURCE_ARCHIVE)
            )
    return out


def values_from_answer(
    answer: dict[str, Any], s: Station, models: list[Model], issued: int,
    quantities: tuple[variables.Variable, ...],
) -> list[FcValue]:
    """Future hours of every given quantity and model from one answer."""
    hourly: dict[str, Any] = answer.get("hourly", {})
    times: list[int] = hourly.get("time", [])
    single = len(models) == 1
    out: list[FcValue] = []
    for m in models:
        for q in quantities:
            col = _series(hourly, q.om_name, m.om_model, single)
            for i, valid in enumerate(times):
                lead_h = (valid - issued) / 3600
                value = _value(col, i)
                if value is not None and 0 < lead_h <= m.max_lead_h:
                    out.append(FcValue(s.id, m.id, issued, valid, lead_h, q.id, value,
                                       SOURCE_ARCHIVE))
    return out


# --- Open-Meteo: latest forecasts ----------------------------------------------


def fetch_forecasts(s: Station, models: list[Model], issued: int) -> FcBatch:
    """The latest atmospheric forecasts at the station (wind, pressure,
    temperatures), one request per endpoint."""
    batch = FcBatch()
    for endpoint in sorted({m.endpoint for m in models}):
        group = [m for m in models if m.endpoint == endpoint]
        url = (
            config.OPEN_METEO_ENSEMBLE_URL
            if endpoint == ENDPOINT_ENSEMBLE
            else config.OPEN_METEO_FORECAST_URL
        )
        answer = om_get(url, _forecast_params(s, group, _ATMOS_HOURLY))
        batch.wind.extend(forecasts_from_answer(answer, s, group, issued))
        batch.values.extend(values_from_answer(answer, s, group, issued, variables.ATMOS_EXTRA))
    return batch


def fetch_marine(s: Station, models: list[Model], issued: int) -> list[FcValue]:
    """The latest wave and sea-temperature forecasts at the station."""
    if not models:
        return []
    answer = om_get(config.OPEN_METEO_MARINE_FORECAST_URL, _forecast_params(s, models, _MARINE_HOURLY))
    return values_from_answer(answer, s, models, issued, variables.MARINE)


def _endpoint_url(m: Model) -> str:
    if m.endpoint == ENDPOINT_MARINE:
        return config.OPEN_METEO_MARINE_FORECAST_URL
    if m.endpoint == ENDPOINT_ENSEMBLE:
        return config.OPEN_METEO_ENSEMBLE_URL
    return config.OPEN_METEO_FORECAST_URL


def fetch_grid_cell(s: Station, m: Model) -> tuple[float, float, float | None]:
    """Where Open-Meteo reads the model for the station: the grid cell's
    (lat, lon) and the height it corrects temperatures to. One model per
    request: with several, the answer names only one cell."""
    q = next(v for v in variables.VARIABLES if v.group == m.group)  # any quantity it serves
    params = {"latitude": str(s.lat), "longitude": str(s.lon), "hourly": q.om_name,
              "models": m.om_model, "forecast_days": "1"}
    answer = om_get(_endpoint_url(m), params)
    elevation = answer.get("elevation")
    return (float(answer["latitude"]), float(answer["longitude"]),
            float(elevation) if elevation is not None else None)


def _forecast_params(s: Station, models: list[Model], hourly: tuple[str, ...]) -> dict[str, str]:
    return {
        "latitude": str(s.lat),
        "longitude": str(s.lon),
        "hourly": ",".join(hourly),
        "models": ",".join(m.om_model for m in models),
        "wind_speed_unit": "kn",
        "timeformat": "unixtime",
        "forecast_days": str(config.FORECAST_HORIZON_DAYS),
    }


# --- Open-Meteo Previous Runs (backfill) ----------------------------------------


def previous_run_lead_h(day: int) -> int:
    """Nominal lead of a day-N value: the middle of its day bucket."""
    return day * 24 + config.PREVIOUS_RUN_LEAD_OFFSET_H


def previous_run_name(name: str, day: int) -> str:
    """Day 0 is the plain variable (latest run); day N `<name>_previous_dayN`."""
    return name if day == 0 else f"{name}_previous_day{day}"


def _previous_params(s: Station, models: list[Model], hourly: tuple[str, ...], past_days: int) -> dict[str, str]:
    names = [previous_run_name(n, d) for d in config.PREVIOUS_RUN_DAYS for n in hourly]
    return {
        "latitude": str(s.lat),
        "longitude": str(s.lon),
        "hourly": ",".join(names),
        "models": ",".join(m.om_model for m in models),
        "wind_speed_unit": "kn",
        "timeformat": "unixtime",
        "past_days": str(past_days),
        "forecast_days": "0",
    }


def fetch_previous_runs(s: Station, models: list[Model], past_days: int) -> FcBatch:
    """What each model forecast 0..7 days ahead for the past `past_days`:
    atmospheric models (wind, pressure, temperatures) or marine models
    (waves, water temperature), whichever `models` are."""
    usable = [m for m in models if m.in_previous_runs]
    if not usable:
        return FcBatch()
    marine = all(m.endpoint == ENDPOINT_MARINE for m in usable)
    hourly = _MARINE_HOURLY if marine else _ATMOS_HOURLY
    answer = om_get(config.OPEN_METEO_PREVIOUS_RUNS_URL, _previous_params(s, usable, hourly, past_days),
                    config.PREVIOUS_RUNS_TIMEOUT_S)
    quantities = variables.MARINE if marine else variables.ATMOS_EXTRA
    wind = [] if marine else previous_runs_from_answer(answer, s, usable)
    return FcBatch(wind, previous_values_from_answer(answer, s, usable, quantities))


def fetch_ensemble_past(s: Station, models: list[Model], past_days: int, now: int) -> FcBatch:
    """Past days of the ensemble-only models (WeatherNext 3) as day 0.

    They are not in Previous Runs, but the ensemble API's `past_days`
    builds each past hour from the latest run before it, which is what
    Previous Runs calls day 0. Hours from `now` on are left out: those
    are real forecasts, saved by the regular collection with their lead.
    """
    usable = [m for m in models if not m.in_previous_runs and m.endpoint == ENDPOINT_ENSEMBLE]
    if not usable:
        return FcBatch()
    params = _forecast_params(s, usable, _ATMOS_HOURLY) | {"past_days": str(past_days), "forecast_days": "1"}
    answer = om_get(config.OPEN_METEO_ENSEMBLE_URL, params)
    wind = [r for r in previous_runs_from_answer(answer, s, usable, days=(0,)) if r.valid < now]
    values = previous_values_from_answer(answer, s, usable, variables.ATMOS_EXTRA, days=(0,))
    return FcBatch(wind, [v for v in values if v.valid < now])


def previous_runs_from_answer(
    answer: dict[str, Any], s: Station, models: list[Model],
    days: tuple[int, ...] = config.PREVIOUS_RUN_DAYS,
) -> list[Forecast]:
    """The wind of a Previous Runs (or past-days) answer, per lead day."""
    hourly: dict[str, Any] = answer.get("hourly", {})
    times: list[int] = hourly.get("time", [])
    single = len(models) == 1
    out: list[Forecast] = []
    for m in models:
        for day in days:
            lead_h = previous_run_lead_h(day)
            if lead_h > m.max_lead_h:
                continue
            cols = [
                _series(hourly, previous_run_name(n, day), m.om_model, single) for n in _WIND_HOURLY
            ]
            out.extend(_previous_rows(s, m, times, cols, lead_h))
    return out


def _previous_rows(
    s: Station, m: Model, times: list[int], cols: list[list[Any]], lead_h: int
) -> list[Forecast]:
    rows: list[Forecast] = []
    for i, valid in enumerate(times):
        wspd = _value(cols[0], i)
        if wspd is None:
            continue
        issued = valid - lead_h * 3600
        rows.append(
            Forecast(s.id, m.id, issued, valid, float(lead_h), wspd,
                     _value(cols[1], i), _value(cols[2], i), SOURCE_PREVIOUS)
        )
    return rows


def previous_values_from_answer(
    answer: dict[str, Any], s: Station, models: list[Model],
    quantities: tuple[variables.Variable, ...], days: tuple[int, ...] = config.PREVIOUS_RUN_DAYS,
) -> list[FcValue]:
    """The generic quantities of a Previous Runs (or past-days) answer."""
    hourly: dict[str, Any] = answer.get("hourly", {})
    times: list[int] = hourly.get("time", [])
    single = len(models) == 1
    out: list[FcValue] = []
    for m in models:
        for day in days:
            lead_h = previous_run_lead_h(day)
            if lead_h > m.max_lead_h:
                continue
            for q in quantities:
                col = _series(hourly, previous_run_name(q.om_name, day), m.om_model, single)
                out.extend(_previous_value_rows(s, m, q.id, times, col, lead_h))
    return out


def _previous_value_rows(
    s: Station, m: Model, var: str, times: list[int], col: list[Any], lead_h: int
) -> list[FcValue]:
    rows: list[FcValue] = []
    for i, valid in enumerate(times):
        value = _value(col, i)
        if value is not None:
            rows.append(FcValue(s.id, m.id, valid - lead_h * 3600, valid, float(lead_h), var,
                                value, SOURCE_PREVIOUS))
    return rows
