"""What the buoy sources (NDBC, Copernicus) share: wind brought to the
models' 10 m, and one reading per quantity and full hour."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence

from modelcheck import config
from modelcheck.storage.store import ObsValue


def height_factor(height_m: float) -> float:
    """Ratio that brings wind measured at `height_m` to the models' 10 m
    (neutral log profile over open sea); 1.0 at 10 m."""
    z0 = config.SEA_ROUGHNESS_M
    return math.log(config.TARGET_HEIGHT_M / z0) / math.log(height_m / z0)


def nearest_hours(times: Sequence[int]) -> dict[int, int]:
    """Full hour -> position in `times` of the reading closest to it, for
    every hour with a reading within the match tolerance."""
    best: dict[int, tuple[int, int]] = {}
    for i, t in enumerate(times):
        hour = (t + 1800) // 3600 * 3600
        offset = abs(t - hour)
        if offset <= config.OBS_MATCH_TOLERANCE_S and (hour not in best or offset < best[hour][0]):
            best[hour] = (offset, i)
    return {hour: i for hour, (_offset, i) in best.items()}


def nearest_to_the_hour(values: list[ObsValue]) -> list[ObsValue]:
    """One value per quantity and hour: the reading closest to the full hour
    (within the match tolerance), stamped at that hour. NDBC sends waves at
    changing minutes (:10, :20, :40, :50), rarely at :00."""
    by_var: dict[str, list[ObsValue]] = defaultdict(list)
    for v in values:
        by_var[v.var].append(v)
    out = []
    for readings in by_var.values():
        for hour, i in nearest_hours([v.obs_time for v in readings]).items():
            out.append(ObsValue(readings[i].station, hour, readings[i].var, readings[i].value))
    return out
