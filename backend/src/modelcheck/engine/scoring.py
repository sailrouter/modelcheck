"""How close each model came to the measured wind (and the other quantities).

Per model and lead-time bucket: bias (forecast minus measured, positive =
too much), mean absolute error, for the wind also the mean absolute
direction error with its mean turn (only where both winds reach
DIRECTION_MIN_KN; in a calm the direction means nothing) and the mean
absolute gust error (only where the station reported a gust and the model
forecasts gusts).

Errors are averaged per measured hour first (an hour with three forecast
runs counts once). The scientific view adds, per cell (`sci`): 95 %
confidence intervals of error and bias, RMSE, the correlation r between
forecast and measurement, the skill against persistence (the measurement
at the forecast's issue time, kept unchanged) and `rank`, shared between
models that are not significantly different (stats.py).

A cell with fewer than MIN_OBS_FOR_SCORE distinct observations gets the
status "not_enough_data" and no numbers: a ranking built on a handful of
hours says nothing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from modelcheck import config
from modelcheck.engine import stats
from modelcheck.engine.variables import KIND_DIRECTION, KIND_SCALAR
from modelcheck.storage.store import Forecast, Observation, Pair, ValuePair

STATUS_OK = "ok"
STATUS_NOT_ENOUGH = "not_enough_data"
_HOUR_S = 3600


@dataclass
class _Track:
    """Per measured hour: (forecast, measured, signed error, persistence
    error or None) of every pair in the cell."""

    hours: dict[int, list[tuple[float, float, float, float | None]]] = field(default_factory=dict)

    def add(self, obs_time: int, fc: float, obs: float, err: float, persist: float | None) -> None:
        self.hours.setdefault(obs_time, []).append((fc, obs, err, persist))

    def n_pairs(self) -> int:
        return sum(len(rows) for rows in self.hours.values())


@dataclass
class _Cell:
    speed: _Track = field(default_factory=_Track)
    dir_err: list[float] = field(default_factory=list)
    gust_err: list[float] = field(default_factory=list)


def hour_of(t: float) -> int:
    """The full hour nearest to `t`."""
    return int((t + _HOUR_S / 2) // _HOUR_S * _HOUR_S)


def issue_hour(obs_time: int, lead_h: float) -> int:
    """The full hour the forecast was made (for persistence)."""
    return hour_of(obs_time - lead_h * _HOUR_S)


def _round(value: float | None, digits: int = config.SCORE_DECIMALS) -> float | None:
    return None if value is None else round(value, digits)


def _hourly(track: _Track) -> dict[str, Any]:
    """Per-hour means, in time order: absolute error by hour, signed error,
    squared error, forecast and measured value."""
    hours = sorted(track.hours)
    rows = [track.hours[h] for h in hours]
    return {
        "hours": hours,
        "abs": {h: stats.mean([abs(r[2]) for r in rs]) for h, rs in zip(hours, rows, strict=True)},
        "err": [stats.mean([r[2] for r in rs]) for rs in rows],
        "sq": [stats.mean([r[2] ** 2 for r in rs]) for rs in rows],
        "fc": [stats.mean([r[0] for r in rs]) for rs in rows],
        "obs": [rs[0][1] for rs in rows],
    }


def _skill(track: _Track, abs_by_hour: dict[int, float]) -> float | None:
    """1 - MAE / MAE of persistence, on the hours where persistence exists:
    above 0 the model beats "the weather stays as it was measured"."""
    model, persist = [], []
    for h, rows in track.hours.items():
        p = [abs(r[3]) for r in rows if r[3] is not None]
        if p:
            model.append(abs_by_hour[h])
            persist.append(stats.mean(p))
    if len(persist) < config.MIN_PAIRED_HOURS or stats.mean(persist) == 0.0:
        return None
    return 1.0 - stats.mean(model) / stats.mean(persist)


def track_summary(track: _Track, kind: str) -> tuple[dict[str, Any], dict[int, float]]:
    """The scientific numbers of one cell, and its absolute error by hour
    (for the paired comparison behind the ranks)."""
    h = _hourly(track)
    mae, mae_ci = stats.mean_ci(list(h["abs"].values()))
    bias, bias_ci = stats.mean_ci(h["err"])
    r = None if kind == KIND_DIRECTION else stats.pearson(h["fc"], h["obs"])
    sci = {
        "mae": _round(mae), "mae_ci": _round(mae_ci), "bias": _round(bias), "bias_ci": _round(bias_ci),
        "rmse": _round(math.sqrt(stats.mean(h["sq"]))), "r": _round(r, config.RATIO_DECIMALS),
        "skill": _round(_skill(track, h["abs"]), config.RATIO_DECIMALS), "n_hours": len(h["hours"]),
    }
    return sci, h["abs"]


def bucket_of(lead_h: float) -> int | None:
    """Index of the lead bucket containing `lead_h`, or None."""
    for i, (start, end) in enumerate(config.LEAD_BUCKETS_H):
        if start <= lead_h < end:
            return i
    return None


def direction_turn(forecast: float, measured: float) -> float:
    """Signed angle from the measured to the forecast direction, -180 to
    +180 degrees: positive when the forecast lies clockwise of the measured
    direction (veered: to the right when you face the wind), negative when
    counter-clockwise (backed)."""
    return (forecast - measured + 180.0) % 360.0 - 180.0


def _add(cell: _Cell, p: Pair, measured: dict[int, Observation]) -> None:
    before = measured.get(issue_hour(p.obs_time, p.lead_h))
    persist = before.wspd - p.obs_wspd if before is not None else None
    cell.speed.add(p.obs_time, p.fc_wspd, p.obs_wspd, p.fc_wspd - p.obs_wspd, persist)
    windy = p.fc_wspd >= config.DIRECTION_MIN_KN and p.obs_wspd >= config.DIRECTION_MIN_KN
    if windy and p.fc_wdir is not None and p.obs_wdir is not None:
        cell.dir_err.append(direction_turn(p.fc_wdir, p.obs_wdir))
    if p.fc_gust is not None and p.obs_gust is not None:
        cell.gust_err.append(abs(p.fc_gust - p.obs_gust))


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), config.SCORE_DECIMALS) if values else None


def _summary(model_id: str, cell: _Cell) -> tuple[dict[str, Any], dict[int, float]]:
    """The row of one model in one bucket, and its absolute error by hour."""
    n_obs = len(cell.speed.hours)
    base: dict[str, Any] = {"model": model_id, "n_obs": n_obs, "n_pairs": cell.speed.n_pairs()}
    if n_obs < config.MIN_OBS_FOR_SCORE:
        return base | {"status": STATUS_NOT_ENOUGH}, {}
    sci, abs_by_hour = track_summary(cell.speed, KIND_SCALAR)
    return base | {
        "status": STATUS_OK,
        "bias_kn": sci["bias"],
        "mae_kn": sci["mae"],
        "dir_mae_deg": _mean([abs(e) for e in cell.dir_err]),
        # Signed mean turn: + forecast veered (clockwise), - backed.
        "dir_bias_deg": _mean(cell.dir_err),
        "gust_mae_kn": _mean(cell.gust_err),
        "sci": sci,
    }, abs_by_hour


def _ranked_bucket(start: float, end: float, summaries: list[tuple[dict[str, Any], dict[int, float]]],
                   mae_key: str) -> dict[str, Any]:
    """One bucket's rows, best error first (unscored after), with shared
    significance ranks. Along the sorted list a rank never goes down: a
    model that scatters so much that no other is significantly better
    still does not rank ahead of a model with a smaller error."""
    ranks = stats.shared_ranks({row["model"]: errs for row, errs in summaries if errs})
    rows = [row for row, _errs in summaries]
    rows.sort(key=_RankKey(mae_key))
    floor = 1
    for row in rows:
        rank = ranks.get(row["model"])
        row["rank"] = None if rank is None else max(rank, floor)
        floor = row["rank"] or floor
    return {"lead_from_h": start, "lead_to_h": end, "models": rows}


class _RankKey:
    """Sort key: scored rows first, smallest `mae_key` first."""

    def __init__(self, mae_key: str) -> None:
        self.mae_key = mae_key

    def __call__(self, row: dict[str, Any]) -> tuple[int, float]:
        if row["status"] != STATUS_OK:
            return (1, 0.0)
        return (0, float(row[self.mae_key]))


def score(pairs: list[Pair], model_ids: list[str],
          measured: dict[int, Observation] | None = None) -> list[dict[str, Any]]:
    """One ranked list of model scores per lead bucket. `measured` (by full
    hour) gives the persistence baseline for the skill score.

    Every id in `model_ids` gets a row in every bucket, an empty one
    ("not enough data", 0 hours) where nothing could be compared yet, so
    a model never silently drops out of the list."""
    measured = measured or {}
    cells: dict[tuple[int, str], _Cell] = {}
    for p in pairs:
        b = bucket_of(p.lead_h)
        if b is not None:
            _add(cells.setdefault((b, p.model), _Cell()), p, measured)
    return [
        _ranked_bucket(start, end, [_summary(m, cells.get((b, m), _Cell())) for m in model_ids], "mae_kn")
        for b, (start, end) in enumerate(config.LEAD_BUCKETS_H)
    ]


# --- Any other quantity (gusts, pressure, waves, temperatures) ----------------


def gust_pairs(pairs: list[Pair]) -> list[ValuePair]:
    """The wind pairs where both the model and the station gave a gust."""
    return [
        ValuePair(p.model, p.lead_h, p.fc_gust, p.obs_gust, p.obs_time)
        for p in pairs
        if p.fc_gust is not None and p.obs_gust is not None
    ]


def value_error(fc: float, obs: float, kind: str) -> float:
    """Signed error: forecast minus measured, or for a direction the turn
    from measured to forecast (+ clockwise)."""
    if kind == KIND_DIRECTION:
        return direction_turn(fc, obs)
    return fc - obs


def _value_summary(model_id: str, track: _Track, kind: str) -> tuple[dict[str, Any], dict[int, float]]:
    """Mean absolute error and bias (the mean signed error; for a direction
    the mean turn, + clockwise), with the scientific numbers."""
    n_obs = len(track.hours)
    base: dict[str, Any] = {"model": model_id, "n_obs": n_obs, "n_pairs": track.n_pairs()}
    if n_obs < config.MIN_OBS_FOR_SCORE:
        return base | {"status": STATUS_NOT_ENOUGH}, {}
    sci, abs_by_hour = track_summary(track, kind)
    return base | {"status": STATUS_OK, "bias": sci["bias"], "mae": sci["mae"], "sci": sci}, abs_by_hour


def score_values(pairs: list[ValuePair], model_ids: list[str], kind: str,
                 measured: dict[int, float] | None = None) -> list[dict[str, Any]]:
    """Like score(), for one quantity, per model and lead bucket. `measured`
    (by full hour) gives the persistence baseline."""
    measured = measured or {}
    tracks: dict[tuple[int, str], _Track] = {}
    for p in pairs:
        b = bucket_of(p.lead_h)
        if b is None:
            continue
        before = measured.get(issue_hour(p.obs_time, p.lead_h))
        persist = value_error(before, p.obs, kind) if before is not None else None
        tracks.setdefault((b, p.model), _Track()).add(
            p.obs_time, p.fc, p.obs, value_error(p.fc, p.obs, kind), persist)
    return [
        _ranked_bucket(start, end, [_value_summary(m, tracks.get((b, m), _Track()), kind)
                                    for m in model_ids], "mae")
        for b, (start, end) in enumerate(config.LEAD_BUCKETS_H)
    ]


# --- Time series for the chart --------------------------------------------


def _mean_direction(dirs: list[float]) -> float | None:
    """Direction of the mean unit vector, degrees FROM, or None."""
    if not dirs:
        return None
    x = sum(math.sin(math.radians(d)) for d in dirs)
    y = sum(math.cos(math.radians(d)) for d in dirs)
    if abs(x) < config.DIRECTION_EPSILON and abs(y) < config.DIRECTION_EPSILON:
        return None
    return round(math.degrees(math.atan2(x, y)) % 360.0, config.SERIES_DECIMALS)


def model_series(forecasts: list[Forecast]) -> dict[str, list[dict[str, Any]]]:
    """Per model, one point per valid hour: mean speed and direction of
    every saved forecast for that hour in the chosen lead bucket."""
    grouped: dict[tuple[str, int], list[Forecast]] = {}
    for f in forecasts:
        grouped.setdefault((f.model, f.valid), []).append(f)
    out: dict[str, list[dict[str, Any]]] = {}
    for (model_id, valid), group in sorted(grouped.items()):
        dirs = [f.wdir for f in group if f.wdir is not None]
        out.setdefault(model_id, []).append(
            {
                "t": valid,
                "wspd": round(sum(f.wspd for f in group) / len(group), config.SERIES_DECIMALS),
                "wdir": _mean_direction(dirs),
            }
        )
    return out


def gust_forecasts(forecasts: list[Forecast]) -> list[tuple[str, int, float]]:
    """(model, valid, gust) of every wind forecast that carries a gust."""
    return [(f.model, f.valid, f.gust) for f in forecasts if f.gust is not None]


def value_series(
    rows: list[tuple[str, int, float]], kind: str, decimals: int
) -> dict[str, list[dict[str, Any]]]:
    """Per model, one point per valid hour from (model, valid, value) rows:
    the mean of every saved forecast for that hour (circular for a
    direction)."""
    grouped: dict[tuple[str, int], list[float]] = {}
    for model_id, valid, value in rows:
        grouped.setdefault((model_id, valid), []).append(value)
    out: dict[str, list[dict[str, Any]]] = {}
    for (model_id, valid), values in sorted(grouped.items()):
        out.setdefault(model_id, []).append({"t": valid, "v": _mean_value(values, kind, decimals)})
    return out


def _mean_value(values: list[float], kind: str, decimals: int) -> float | None:
    if kind == KIND_DIRECTION:
        return _mean_direction(values)
    return round(sum(values) / len(values), decimals)
