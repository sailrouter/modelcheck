"""Every model's forecasts from Open-Meteo: the latest runs, the Previous
Runs archive (backfill), the ensemble's past days and the grid cell a model
is read at.

Open-Meteo suffixes each hourly key with the model id when several models
are requested at once, and leaves the suffix off for a single model;
`_series` handles both.
"""

from __future__ import annotations

from typing import Any

from modelcheck import config
from modelcheck.collect.sources import web
from modelcheck.collect.sources.batch import SOURCE_ARCHIVE, SOURCE_PREVIOUS, FcBatch
from modelcheck.engine import variables
from modelcheck.engine.catalogue import ENDPOINT_ENSEMBLE, ENDPOINT_MARINE, Model, Station
from modelcheck.storage.store import FcValue, Forecast

_WIND_HOURLY = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
_ATMOS_HOURLY = _WIND_HOURLY + tuple(v.om_name for v in variables.ATMOS_EXTRA)
_MARINE_HOURLY = tuple(v.om_name for v in variables.MARINE)


# --- Reading answers ------------------------------------------------------------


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


# --- Latest forecasts ------------------------------------------------------------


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
        answer = web.om_get(url, _forecast_params(s, group, _ATMOS_HOURLY))
        batch.wind.extend(forecasts_from_answer(answer, s, group, issued))
        batch.values.extend(values_from_answer(answer, s, group, issued, variables.ATMOS_EXTRA))
    return batch


def fetch_marine(s: Station, models: list[Model], issued: int) -> list[FcValue]:
    """The latest wave and sea-temperature forecasts at the station."""
    if not models:
        return []
    answer = web.om_get(config.OPEN_METEO_MARINE_FORECAST_URL, _forecast_params(s, models, _MARINE_HOURLY))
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
    answer = web.om_get(_endpoint_url(m), params)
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


# --- Previous Runs (backfill) -----------------------------------------------------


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
    answer = web.om_get(config.OPEN_METEO_PREVIOUS_RUNS_URL, _previous_params(s, usable, hourly, past_days),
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
    answer = web.om_get(config.OPEN_METEO_ENSEMBLE_URL, params)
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
