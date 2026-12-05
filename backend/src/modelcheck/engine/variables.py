"""The quantities the Model check compares, besides the wind itself.

Wind (speed with direction) and gusts keep their own tables and scores
(store.observations / store.forecasts). Every other quantity is a single
number per hour and goes through the generic tables (store.obs_values /
store.fc_values) and the generic score (scoring.score_values).

`group` says which models forecast it: the atmospheric models (wind, air
pressure, temperature), the wave models, or the sea-temperature model.
`om_name` is the Open-Meteo hourly variable (forecast or marine API).
`kind` "direction" scores the smallest angle between two directions and has
no bias; "scalar" scores bias and mean absolute error.
"""

from __future__ import annotations

from dataclasses import dataclass

GROUP_ATMOS = "atmos"
GROUP_WAVE = "wave"
GROUP_SST = "sst"

KIND_SCALAR = "scalar"
KIND_DIRECTION = "direction"

WIND = "wind"
GUST = "gust"
WAVE_HEIGHT = "wave_height"


@dataclass(frozen=True)
class Variable:
    id: str
    label: str
    unit: str
    kind: str
    group: str
    om_name: str
    decimals: int
    # Chart: the value axis starts at zero (wind, waves) or fits the data (pressure).
    from_zero: bool


VARIABLES: tuple[Variable, ...] = (
    Variable(WIND, "Wind", "kn", KIND_SCALAR, GROUP_ATMOS, "wind_speed_10m", 1, True),
    Variable(GUST, "Gusts", "kn", KIND_SCALAR, GROUP_ATMOS, "wind_gusts_10m", 1, True),
    Variable("pressure", "Air pressure", "hPa", KIND_SCALAR, GROUP_ATMOS, "pressure_msl", 1, False),
    Variable("temperature", "Air temperature", "°C", KIND_SCALAR, GROUP_ATMOS, "temperature_2m", 1, False),
    Variable("dewpoint", "Dew point", "°C", KIND_SCALAR, GROUP_ATMOS, "dew_point_2m", 1, False),
    Variable(WAVE_HEIGHT, "Wave height", "m", KIND_SCALAR, GROUP_WAVE, "wave_height", 2, True),
    Variable("wave_period", "Wave period", "s", KIND_SCALAR, GROUP_WAVE, "wave_period", 1, True),
    Variable("wave_direction", "Wave direction", "°", KIND_DIRECTION, GROUP_WAVE, "wave_direction", 0, True),
    Variable("water_temp", "Water temperature", "°C", KIND_SCALAR, GROUP_SST, "sea_surface_temperature", 1, False),
)

_BY_ID = {v.id: v for v in VARIABLES}
# The page shows each quantity's name and meaning from its locale files
# (var.<id>.label / var.<id>.description); `label` here is the English
# name the chat brief uses.

# Generic quantities (all but wind and gusts), by the API they come from.
ATMOS_EXTRA = tuple(v for v in VARIABLES if v.group == GROUP_ATMOS and v.id not in (WIND, GUST))
MARINE = tuple(v for v in VARIABLES if v.group in (GROUP_WAVE, GROUP_SST))


def variable(variable_id: str) -> Variable | None:
    return _BY_ID.get(variable_id)


def is_generic(variable_id: str) -> bool:
    """True for quantities stored in the generic tables."""
    return variable_id not in (WIND, GUST)
