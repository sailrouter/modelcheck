"""The shape of every request and answer, for validation and for the
OpenAPI schema the frontend's types are generated from
(scripts/generate-api-types.sh)."""

from __future__ import annotations

from pydantic import BaseModel


class ErrorBody(BaseModel):
    """A refused request: a code the page writes out in its language."""

    error: str


# --- Stations -------------------------------------------------------------------


class StationSummary(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    kind: str
    region: str
    source: str


class VariableDef(BaseModel):
    id: str
    label: str
    unit: str
    kind: str
    decimals: int
    from_zero: bool


class Method(BaseModel):
    """The numbers the method box and the about page name."""

    tolerance_min: int
    roughness_m: float
    target_height_m: float
    delay_h: int
    direction_min_kn: float
    min_hours: int
    forecast_interval_h: int
    ci_percent: int
    # Hours two models must share before they are compared (ranks, skill).
    paired_hours: int
    # Upper limit of the lag-1 autocorrelation used for the confidence intervals.
    autocorr_max: float


class StationList(BaseModel):
    stations: list[StationSummary]
    tracked: list[str]
    lead_buckets_h: list[list[int]]
    min_obs: int
    chat_available: bool
    variables: list[VariableDef]
    method: Method


class ModelOut(BaseModel):
    id: str
    label: str
    group: str
    provider: str
    kind: str
    resolution_km: float
    max_lead_h: int
    domain: list[float] | None


class StationDetail(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    note: str
    curated: bool
    region: str
    source: str
    kind: str
    coast_km: float
    elevation_m: float | None
    country: str
    operator: str
    description: str | None
    height_m: float
    map_half_span_deg: float
    tracked: bool
    last_viewed: int | None
    silent: bool
    record_since: int | None
    short_record: bool
    variables: list[str]
    models: list[ModelOut]


class Cell(BaseModel):
    lat: float
    lon: float
    elevation_m: float | None
    km: float
    compass: str


class ModelCells(BaseModel):
    station: str
    cells: dict[str, Cell]


class RecentStation(BaseModel):
    """A station someone viewed lately, and when (UNIX seconds)."""

    id: str
    name: str
    viewed: int


class Recent(BaseModel):
    stations: list[RecentStation]


class TrackRequest(BaseModel):
    station: str


class Track(BaseModel):
    station: str
    tracked: bool
    loading: bool
    silent: bool


class Status(BaseModel):
    """What the collector is loading right now."""

    busy: bool
    phase: str
    done: int
    total: int
    step: str
    current: str
    started_at: float
    finished_at: int


# --- Scores and series --------------------------------------------------------------


class Sci(BaseModel):
    """The scientific view's numbers of one model in one lead bucket."""

    mae: float | None = None
    mae_ci: float | None = None
    bias: float | None = None
    bias_ci: float | None = None
    rmse: float | None = None
    r: float | None = None
    skill: float | None = None
    n_hours: int


class ScoreRow(BaseModel):
    """One model in one lead bucket. Wind rows carry the *_kn and direction
    fields, other quantities `mae` and `bias`; a row with too few hours
    (status not_enough_data) carries only the counts."""

    model: str
    label: str
    n_obs: int
    n_pairs: int
    status: str
    rank: int | None = None
    bias_kn: float | None = None
    mae_kn: float | None = None
    dir_mae_deg: float | None = None
    dir_bias_deg: float | None = None
    gust_mae_kn: float | None = None
    bias: float | None = None
    mae: float | None = None
    sci: Sci | None = None


class Bucket(BaseModel):
    lead_from_h: int
    lead_to_h: int
    models: list[ScoreRow]


class Scores(BaseModel):
    station: str
    var: str
    since: int
    until: int
    buckets: list[Bucket]


class SeriesPoint(BaseModel):
    """One hour: wind (wspd, wdir, gust) or any other quantity (v)."""

    t: int
    wspd: float | None = None
    wdir: float | None = None
    gust: float | None = None
    v: float | None = None


class Series(BaseModel):
    station: str
    var: str
    since: int
    until: int
    bucket: list[int]
    observations: list[SeriesPoint]
    models: dict[str, list[SeriesPoint]]


# --- SR.Intelligence ---------------------------------------------------------------


class ExplainRequest(BaseModel):
    """The selection to explain. Nothing else is read: no text from the
    page ever reaches the model."""

    station: str
    days: int | None = None
    bucket: int | None = None
    var: str | None = None
    lang: str | None = None


class Explanation(BaseModel):
    explanation: str


class Description(BaseModel):
    description: str
