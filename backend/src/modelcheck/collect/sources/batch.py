"""What one fetch hands to the store.

Besides the wind (store.Observation / store.Forecast) every fetch brings
the generic quantities of variables.py (store.ObsValue / store.FcValue):
air pressure, temperature and dew point with the atmospheric models;
waves and water temperature from the Marine API.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from modelcheck.storage.store import FcValue, Forecast, Observation, ObsValue

# Where a saved forecast came from: the regular collection of the latest
# runs, or Open-Meteo's Previous Runs (and past days) for a backfill.
SOURCE_ARCHIVE = "archive"
SOURCE_PREVIOUS = "previous_runs"


@dataclass
class ObsBatch:
    """Measured wind plus the other measured quantities of one fetch."""

    wind: list[Observation] = field(default_factory=list)
    values: list[ObsValue] = field(default_factory=list)
    # Anemometer height above the sea found in the data itself (Copernicus
    # files carry it), or None.
    height_m: float | None = None

    def extend(self, other: ObsBatch) -> None:
        self.wind.extend(other.wind)
        self.values.extend(other.values)
        self.height_m = other.height_m if other.height_m is not None else self.height_m


@dataclass
class FcBatch:
    """Wind forecasts plus the forecasts of the other quantities."""

    wind: list[Forecast] = field(default_factory=list)
    values: list[FcValue] = field(default_factory=list)

    def extend(self, other: FcBatch) -> None:
        self.wind.extend(other.wind)
        self.values.extend(other.values)
