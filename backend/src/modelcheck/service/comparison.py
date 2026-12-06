"""The comparison itself: ranked scores per lead bucket, and the measured and
forecast hours behind them, for one station and quantity.

Only times at least config.PUBLIC_DELAY_S in the past are ever returned:
Google's real-time terms cover WeatherNext 3 data newer than one hour.
"""

from __future__ import annotations

import time
from typing import Any

from modelcheck import config
from modelcheck.engine import scoring
from modelcheck.engine.catalogue import Station, model, models_for, primary_variable, station
from modelcheck.engine.variables import GUST, VARIABLES, WIND, Variable, variable
from modelcheck.storage import store

WIND_VARIABLE = next(v for v in VARIABLES if v.id == WIND)


def clamp(value: int | None, default: int, top: int) -> int:
    """`value` within 1..top, or `default` when none was given."""
    return default if value is None else max(1, min(value, top))


def window(days: int | None) -> tuple[int, int]:
    """(since, until) for the requested number of days, ending one public
    delay before now."""
    n = clamp(days, config.SCORE_WINDOW_DAYS_DEFAULT, config.SCORE_WINDOW_DAYS_MAX)
    until = int(time.time()) - config.PUBLIC_DELAY_S
    return until - n * 86400, until


def bucket_index(bucket: int | None) -> int:
    """The 0-based lead bucket for the page's 1-based `bucket` (default the first)."""
    return clamp(bucket, 1, len(config.LEAD_BUCKETS_H)) - 1


def variable_of(var_id: str | None) -> Variable:
    """The quantity asked for; wind when missing or unknown."""
    return variable(var_id or WIND) or WIND_VARIABLE


def variable_defs() -> list[dict[str, Any]]:
    """What the page needs to show each quantity."""
    return [
        {"id": v.id, "label": v.label, "unit": v.unit, "kind": v.kind,
         "decimals": v.decimals, "from_zero": v.from_zero}
        for v in VARIABLES
    ]


def method_body() -> dict[str, Any]:
    """The numbers behind the comparison, for the page's method box (taken
    from the settings, so the text always matches what is computed)."""
    return {
        "tolerance_min": config.OBS_MATCH_TOLERANCE_S // 60,
        "roughness_m": config.SEA_ROUGHNESS_M,
        "target_height_m": config.TARGET_HEIGHT_M,
        "delay_h": config.PUBLIC_DELAY_S // 3600,
        "direction_min_kn": config.DIRECTION_MIN_KN,
        "min_hours": config.MIN_OBS_FOR_SCORE,
        "forecast_interval_h": config.FORECAST_INTERVAL_S // 3600,
        "ci_percent": config.CI_PERCENT,
        "paired_hours": config.MIN_PAIRED_HOURS,
        "autocorr_max": config.AUTOCORR_MAX,
    }


def available_variables(s: Station) -> list[str]:
    """The quantities this station can be compared on: its primary one
    always (wind, or the wave height of a platform without an anemometer),
    gusts once it has reported one, others once measured and forecast here."""
    measured = store.measured_variables(s.id)
    if store.has_gusts(s.id):
        measured.add(GUST)
    primary = primary_variable(s)
    return [v.id for v in VARIABLES
            if v.id == primary or (v.id in measured and models_for(s, v.id))]


def _measured(station_id: str, v: Variable, since: int, until: int) -> dict[int, Any]:
    """The measurements by full hour, from the longest lead time before the
    window on: the persistence baseline of the skill score."""
    start = since - int(config.LEAD_BUCKETS_H[-1][1] * 3600)
    if v.id in (WIND, GUST):
        obs = store.observations(station_id, start, until)
        if v.id == WIND:
            return {scoring.hour_of(o.obs_time): o for o in obs}
        return {scoring.hour_of(o.obs_time): o.gust for o in obs if o.gust is not None}
    return {scoring.hour_of(o.obs_time): o.value for o in store.obs_values(station_id, v.id, start, until)}


def _scored(station_id: str, v: Variable, since: int, until: int) -> list[dict[str, Any]]:
    s = station(station_id)
    model_ids = [m.id for m in models_for(s, v.id)] if s else []
    measured = _measured(station_id, v, since, until)
    if v.id == WIND:
        return scoring.score(store.pairs(station_id, since, until), model_ids, measured)
    if v.id == GUST:
        pairs = scoring.gust_pairs(store.pairs(station_id, since, until))
    else:
        pairs = store.value_pairs(station_id, v.id, since, until)
    return scoring.score_values(pairs, model_ids, v.kind, measured)


def scores_body(station_id: str, days: int | None, var_id: str | None) -> dict[str, Any]:
    """Ranked scores per lead bucket for one quantity, each row with its model's label."""
    since, until = window(days)
    v = variable_of(var_id)
    buckets = _scored(station_id, v, since, until)
    for b in buckets:
        for row in b["models"]:
            m = model(row["model"])
            row["label"] = m.label if m else row["model"]
    return {"station": station_id, "var": v.id, "since": since, "until": until,
            "buckets": buckets}


def series_body(station_id: str, days: int | None, bucket: int | None, var_id: str | None) -> dict[str, Any]:
    """The measured values and each model's forecast for the same hours, in one lead bucket."""
    since, until = window(days)
    v = variable_of(var_id)
    lead_min, lead_max = config.LEAD_BUCKETS_H[bucket_index(bucket)]
    head = {"station": station_id, "var": v.id, "since": since, "until": until,
            "bucket": [lead_min, lead_max]}
    span = (since, until, lead_min, lead_max)
    if v.id == WIND:
        return head | _wind_series(station_id, span)
    points, rows = _value_points(station_id, v, span)
    return head | {"observations": points,
                   "models": scoring.value_series(rows, v.kind, v.decimals)}


def _wind_series(station_id: str, span: tuple[int, int, float, float]) -> dict[str, Any]:
    since, until, lead_min, lead_max = span
    obs = store.observations(station_id, since, until)
    forecasts = store.forecasts_in_bucket(station_id, since, until, lead_min, lead_max)
    return {
        "observations": [
            {"t": o.obs_time, "wspd": o.wspd, "wdir": o.wdir, "gust": o.gust} for o in obs
        ],
        "models": scoring.model_series(forecasts),
    }


def _value_points(
    station_id: str, v: Variable, span: tuple[int, int, float, float]
) -> tuple[list[dict[str, Any]], list[tuple[str, int, float]]]:
    """Measured points and (model, valid, value) forecast rows of one quantity."""
    since, until, lead_min, lead_max = span
    if v.id == GUST:
        obs = store.observations(station_id, since, until)
        forecasts = store.forecasts_in_bucket(station_id, since, until, lead_min, lead_max)
        points = [{"t": o.obs_time, "v": o.gust} for o in obs if o.gust is not None]
        return points, scoring.gust_forecasts(forecasts)
    measured = store.obs_values(station_id, v.id, since, until)
    forecast = store.fc_values_in_bucket(station_id, v.id, since, until, lead_min, lead_max)
    return ([{"t": o.obs_time, "v": o.value} for o in measured],
            [(f.model, f.valid, f.value) for f in forecast])
