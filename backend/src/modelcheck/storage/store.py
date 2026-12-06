"""SQLite storage for observations and saved forecasts.

Every forecast is stored with the moment it was issued (fetched), so a
measurement is only ever compared with forecasts that existed before it.
That is the whole fairness of the comparison: a forecast written down
after the fact already knew the answer.

Times are UNIX seconds (UTC), speeds knots, directions degrees FROM.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from modelcheck import config

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    station  TEXT    NOT NULL,
    obs_time INTEGER NOT NULL,
    wspd     REAL    NOT NULL,
    wdir     REAL,
    gust     REAL,
    PRIMARY KEY (station, obs_time)
);
CREATE TABLE IF NOT EXISTS forecasts (
    station TEXT    NOT NULL,
    model   TEXT    NOT NULL,
    issued  INTEGER NOT NULL,
    valid   INTEGER NOT NULL,
    lead_h  REAL    NOT NULL,
    wspd    REAL    NOT NULL,
    wdir    REAL,
    gust    REAL,
    source  TEXT    NOT NULL,
    PRIMARY KEY (station, model, issued, valid)
);
CREATE INDEX IF NOT EXISTS forecasts_by_valid ON forecasts (station, valid);
CREATE TABLE IF NOT EXISTS obs_values (
    station  TEXT    NOT NULL,
    obs_time INTEGER NOT NULL,
    var      TEXT    NOT NULL,
    value    REAL    NOT NULL,
    PRIMARY KEY (station, obs_time, var)
);
CREATE TABLE IF NOT EXISTS fc_values (
    station TEXT    NOT NULL,
    model   TEXT    NOT NULL,
    issued  INTEGER NOT NULL,
    valid   INTEGER NOT NULL,
    lead_h  REAL    NOT NULL,
    var     TEXT    NOT NULL,
    value   REAL    NOT NULL,
    source  TEXT    NOT NULL,
    PRIMARY KEY (station, model, issued, valid, var)
);
CREATE INDEX IF NOT EXISTS fc_values_by_valid ON fc_values (station, var, valid);
CREATE TABLE IF NOT EXISTS tracked (
    station     TEXT    PRIMARY KEY,
    last_viewed INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS station_meta (
    station  TEXT PRIMARY KEY,
    height_m REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS llm_usage (
    day           TEXT PRIMARY KEY,
    requests      INTEGER NOT NULL,
    tokens        INTEGER NOT NULL,
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    cached_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS silent (
    station TEXT PRIMARY KEY,
    since   INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS model_cells (
    station     TEXT NOT NULL,
    model       TEXT NOT NULL,
    lat         REAL NOT NULL,
    lon         REAL NOT NULL,
    elevation_m REAL,
    PRIMARY KEY (station, model)
);
CREATE TABLE IF NOT EXISTS loads (
    station   TEXT PRIMARY KEY,
    loaded_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS station_info (
    station      TEXT PRIMARY KEY,
    elevation_m  REAL
);
CREATE TABLE IF NOT EXISTS station_descriptions (
    station      TEXT NOT NULL,
    lang         TEXT NOT NULL,
    description  TEXT NOT NULL,
    described_by TEXT NOT NULL,
    PRIMARY KEY (station, lang)
);
"""

# Columns added to a table after it was first made (see add_missing_columns):
# the tokens split by price (input not cached, cached input, output with the
# reasoning), so the admin page can price them; before, only the total.
_ADDED_COLUMNS = (
    ("llm_usage", "input_tokens", "INTEGER NOT NULL DEFAULT 0"),
    ("llm_usage", "cached_tokens", "INTEGER NOT NULL DEFAULT 0"),
    ("llm_usage", "output_tokens", "INTEGER NOT NULL DEFAULT 0"),
)

# One row per (observation at a full hour, forecast for that hour issued
# before it). The observation is rounded to the nearest hour and kept
# only within the match tolerance.
_PAIRS_SQL = """
SELECT f.model, f.lead_h, f.wspd, f.wdir, f.gust,
       o.wspd, o.wdir, o.gust, o.obs_time
FROM observations o
JOIN forecasts f
  ON f.station = o.station
 AND f.valid = ((o.obs_time + 1800) / 3600) * 3600
WHERE o.station = ?
  AND o.obs_time BETWEEN ? AND ?
  AND ABS(o.obs_time - ((o.obs_time + 1800) / 3600) * 3600) <= ?
  AND f.issued < o.obs_time
"""

# The same matching for a generic quantity.
_VALUE_PAIRS_SQL = """
SELECT f.model, f.lead_h, f.value, o.value, o.obs_time
FROM obs_values o
JOIN fc_values f
  ON f.station = o.station AND f.var = o.var
 AND f.valid = ((o.obs_time + 1800) / 3600) * 3600
WHERE o.station = ? AND o.var = ?
  AND o.obs_time BETWEEN ? AND ?
  AND ABS(o.obs_time - ((o.obs_time + 1800) / 3600) * 3600) <= ?
  AND f.issued < o.obs_time
"""


@dataclass(frozen=True)
class Observation:
    station: str
    obs_time: int
    wspd: float
    wdir: float | None
    gust: float | None


@dataclass(frozen=True)
class Forecast:
    station: str
    model: str
    issued: int
    valid: int
    lead_h: float
    wspd: float
    wdir: float | None
    gust: float | None
    source: str


@dataclass(frozen=True)
class ObsValue:
    """One measured value of a generic quantity (variables.py)."""

    station: str
    obs_time: int
    var: str
    value: float


@dataclass(frozen=True)
class FcValue:
    """One forecast value of a generic quantity."""

    station: str
    model: str
    issued: int
    valid: int
    lead_h: float
    var: str
    value: float
    source: str


@dataclass(frozen=True)
class ValuePair:
    """A forecast value and the measured value for the same hour."""

    model: str
    lead_h: float
    fc: float
    obs: float
    obs_time: int


@dataclass(frozen=True)
class Pair:
    """A forecast and the observation for the same hour."""

    model: str
    lead_h: float
    fc_wspd: float
    fc_wdir: float | None
    fc_gust: float | None
    obs_wspd: float
    obs_wdir: float | None
    obs_gust: float | None
    obs_time: int


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    """A connection for one request or job: committed, then closed."""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE, timeout=config.DB_TIMEOUT_S)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _db() as conn:
        conn.executescript(_SCHEMA)
        add_missing_columns(conn)


def add_missing_columns(conn: sqlite3.Connection) -> None:
    """Columns added after a table was first made: a database from before
    gets them on start, with their default for the rows it already has."""
    for table, column, kind in _ADDED_COLUMNS:
        # Table, column and type come from _ADDED_COLUMNS, never from outside.
        have = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in have:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


def insert_observations(rows: Iterable[Observation]) -> int:
    data = [(r.station, r.obs_time, r.wspd, r.wdir, r.gust) for r in rows]
    with _db() as conn:
        cur = conn.executemany(
            "INSERT OR IGNORE INTO observations VALUES (?, ?, ?, ?, ?)", data
        )
        return cur.rowcount


def insert_forecasts(rows: Iterable[Forecast]) -> int:
    data = [
        (r.station, r.model, r.issued, r.valid, r.lead_h, r.wspd, r.wdir, r.gust, r.source)
        for r in rows
    ]
    with _db() as conn:
        cur = conn.executemany(
            "INSERT OR IGNORE INTO forecasts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", data
        )
        return cur.rowcount


def pairs(station: str, since: int, until: int) -> list[Pair]:
    """Matched forecast/observation pairs for a station in [since, until]."""
    params = (station, since, until, config.OBS_MATCH_TOLERANCE_S)
    with _db() as conn:
        rows = conn.execute(_PAIRS_SQL, params).fetchall()
    return [Pair(*row) for row in rows]


def observations(station: str, since: int, until: int) -> list[Observation]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT station, obs_time, wspd, wdir, gust FROM observations "
            "WHERE station = ? AND obs_time BETWEEN ? AND ? ORDER BY obs_time",
            (station, since, until),
        ).fetchall()
    return [Observation(*row) for row in rows]


def forecasts_in_bucket(
    station: str, since: int, until: int, lead_min: float, lead_max: float
) -> list[Forecast]:
    """Forecasts valid in [since, until] with lead in [lead_min, lead_max)."""
    with _db() as conn:
        rows = conn.execute(
            "SELECT station, model, issued, valid, lead_h, wspd, wdir, gust, source "
            "FROM forecasts WHERE station = ? AND valid BETWEEN ? AND ? "
            "AND lead_h >= ? AND lead_h < ? ORDER BY valid",
            (station, since, until, lead_min, lead_max),
        ).fetchall()
    return [Forecast(*row) for row in rows]


# --- Generic quantities ---------------------------------------------------------


def insert_obs_values(rows: Iterable[ObsValue]) -> int:
    data = [(r.station, r.obs_time, r.var, r.value) for r in rows]
    with _db() as conn:
        return conn.executemany(
            "INSERT OR IGNORE INTO obs_values VALUES (?, ?, ?, ?)", data
        ).rowcount


def insert_fc_values(rows: Iterable[FcValue]) -> int:
    data = [(r.station, r.model, r.issued, r.valid, r.lead_h, r.var, r.value, r.source) for r in rows]
    with _db() as conn:
        return conn.executemany(
            "INSERT OR IGNORE INTO fc_values VALUES (?, ?, ?, ?, ?, ?, ?, ?)", data
        ).rowcount


def value_pairs(station: str, var: str, since: int, until: int) -> list[ValuePair]:
    params = (station, var, since, until, config.OBS_MATCH_TOLERANCE_S)
    with _db() as conn:
        return [ValuePair(*row) for row in conn.execute(_VALUE_PAIRS_SQL, params).fetchall()]


def obs_values(station: str, var: str, since: int, until: int) -> list[ObsValue]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT station, obs_time, var, value FROM obs_values WHERE station = ? AND var = ? "
            "AND obs_time BETWEEN ? AND ? ORDER BY obs_time",
            (station, var, since, until),
        ).fetchall()
    return [ObsValue(*row) for row in rows]


def fc_values_in_bucket(
    station: str, var: str, since: int, until: int, lead_min: float, lead_max: float
) -> list[FcValue]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT station, model, issued, valid, lead_h, var, value, source FROM fc_values "
            "WHERE station = ? AND var = ? AND valid BETWEEN ? AND ? AND lead_h >= ? AND lead_h < ? "
            "ORDER BY valid",
            (station, var, since, until, lead_min, lead_max),
        ).fetchall()
    return [FcValue(*row) for row in rows]


def measured_variables(station: str) -> set[str]:
    """The generic quantities this station has measured at least once."""
    with _db() as conn:
        rows = conn.execute("SELECT DISTINCT var FROM obs_values WHERE station = ?", (station,))
        return {r[0] for r in rows.fetchall()}


def has_gusts(station: str) -> bool:
    with _db() as conn:
        row = conn.execute(
            "SELECT 1 FROM observations WHERE station = ? AND gust IS NOT NULL LIMIT 1", (station,)
        ).fetchone()
    return row is not None


# Every measured hour of a station, wind or any other quantity (a wave buoy
# without an anemometer has only the latter).
_MEASURED_TIMES_SQL = (
    "SELECT obs_time FROM observations WHERE station = ?1 AND obs_time >= ?2 "
    "UNION SELECT obs_time FROM obs_values WHERE station = ?1 AND obs_time >= ?2"
)


def first_observation(station: str) -> int | None:
    """Time of the station's oldest stored measurement, or None."""
    with _db() as conn:
        row = conn.execute(f"SELECT MIN(obs_time) FROM ({_MEASURED_TIMES_SQL})", (station, 0)).fetchone()  # noqa: S608 (fixed SQL)
    return row[0] if row and row[0] is not None else None


def observation_times(station: str, since: int) -> list[int]:
    """Times of the station's stored measurements from `since` on, oldest first."""
    with _db() as conn:
        rows = conn.execute(f"{_MEASURED_TIMES_SQL} ORDER BY obs_time", (station, since)).fetchall()
    return [r[0] for r in rows]


def last_forecast_issued(station: str | None, source: str) -> int | None:
    """Issue time of the newest forecast of that source, for one station or
    (station None) for all of them."""
    sql = "SELECT MAX(issued) FROM forecasts WHERE source = ?"
    params: tuple[str, ...] = (source,)
    if station is not None:
        sql += " AND station = ?"
        params = (source, station)
    with _db() as conn:
        row = conn.execute(sql, params).fetchone()
    return row[0] if row and row[0] is not None else None


def loaded_at(station: str) -> int | None:
    """When the station's data was last loaded on demand, or None."""
    with _db() as conn:
        row = conn.execute("SELECT loaded_at FROM loads WHERE station = ?", (station,)).fetchone()
    return row[0] if row else None


def model_cells(station: str) -> dict[str, tuple[float, float, float | None]]:
    """Where each model is read for the station: model -> (lat, lon, elevation)."""
    with _db() as conn:
        rows = conn.execute(
            "SELECT model, lat, lon, elevation_m FROM model_cells WHERE station = ?", (station,)
        ).fetchall()
    return {r[0]: (r[1], r[2], r[3]) for r in rows}


def set_model_cell(station: str, model: str, cell: tuple[float, float, float | None]) -> None:
    with _db() as conn:
        conn.execute("INSERT OR REPLACE INTO model_cells VALUES (?, ?, ?, ?, ?)",
                     (station, model, *cell))


def clear_loaded(station: str) -> None:
    with _db() as conn:
        conn.execute("DELETE FROM loads WHERE station = ?", (station,))


def set_loaded(station: str, when: int) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT INTO loads VALUES (?, ?) "
            "ON CONFLICT(station) DO UPDATE SET loaded_at = excluded.loaded_at",
            (station, when),
        )


# --- Tracked stations -------------------------------------------------------


def touch_tracked(station: str, now: int) -> bool:
    """Mark the station as just viewed; True when it was not tracked before."""
    with _db() as conn:
        known = conn.execute("SELECT 1 FROM tracked WHERE station = ?", (station,)).fetchone()
        conn.execute(
            "INSERT INTO tracked VALUES (?, ?) "
            "ON CONFLICT(station) DO UPDATE SET last_viewed = excluded.last_viewed",
            (station, now),
        )
    return known is None


def tracked() -> list[tuple[str, int]]:
    """(station, last_viewed) of every tracked station, most recent first."""
    with _db() as conn:
        return conn.execute(
            "SELECT station, last_viewed FROM tracked ORDER BY last_viewed DESC"
        ).fetchall()


def seed_tracked(stations: list[str], now: int) -> None:
    """Track these stations when nothing is tracked yet (first start)."""
    with _db() as conn:
        if conn.execute("SELECT 1 FROM tracked LIMIT 1").fetchone() is None:
            conn.executemany("INSERT INTO tracked VALUES (?, ?)", [(s, now) for s in stations])


@dataclass(frozen=True)
class LlmUsage:
    """One call's tokens: the total (for the daily budget) and its parts by price."""

    total: int
    input: int = 0
    cached: int = 0
    output: int = 0


def add_llm_usage(day: str, usage: LlmUsage) -> None:
    """Count one SR.Intelligence call and its tokens for the UTC day (YYYY-MM-DD)."""
    with _db() as conn:
        conn.execute(
            "INSERT INTO llm_usage (day, requests, tokens, input_tokens, cached_tokens, output_tokens) "
            "VALUES (?, 1, ?, ?, ?, ?) ON CONFLICT(day) DO UPDATE SET "
            "requests = requests + 1, tokens = tokens + excluded.tokens, "
            "input_tokens = input_tokens + excluded.input_tokens, "
            "cached_tokens = cached_tokens + excluded.cached_tokens, "
            "output_tokens = output_tokens + excluded.output_tokens",
            (day, usage.total, usage.input, usage.cached, usage.output),
        )


def llm_tokens(day: str) -> int:
    """Tokens used on that UTC day so far."""
    with _db() as conn:
        row = conn.execute("SELECT tokens FROM llm_usage WHERE day = ?", (day,)).fetchone()
    return int(row[0]) if row else 0


def mark_silent(station: str, now: int) -> None:
    """The station sent nothing for a week: stop tracking it, hide it."""
    with _db() as conn:
        conn.execute("INSERT OR REPLACE INTO silent VALUES (?, ?)", (station, now))
        conn.execute("DELETE FROM tracked WHERE station = ?", (station,))


def silent_stations(since: int) -> set[str]:
    """Stations found silent at or after `since` (older verdicts have lapsed)."""
    with _db() as conn:
        rows = conn.execute("SELECT station FROM silent WHERE since >= ?", (since,)).fetchall()
    return {r[0] for r in rows}


def untrack(stale_before: int, keep_most: int) -> list[str]:
    """Drop stations unseen since `stale_before`, then all but the
    `keep_most` most recently viewed. Returns the dropped ids."""
    rows = tracked()
    dropped = [s for i, (s, seen) in enumerate(rows) if seen < stale_before or i >= keep_most]
    with _db() as conn:
        conn.executemany("DELETE FROM tracked WHERE station = ?", [(s,) for s in dropped])
    return dropped


def station_heights() -> dict[str, float]:
    """Anemometer heights read from NDBC station pages, by station id."""
    with _db() as conn:
        return dict(conn.execute("SELECT station, height_m FROM station_meta").fetchall())


def set_station_height(station: str, height_m: float) -> None:
    with _db() as conn:
        conn.execute("INSERT OR REPLACE INTO station_meta VALUES (?, ?)", (station, height_m))


def station_elevation(station: str) -> float | None:
    """Site elevation read from the NDBC station page, or None."""
    with _db() as conn:
        row = conn.execute(
            "SELECT elevation_m FROM station_info WHERE station = ?", (station,)
        ).fetchone()
    return float(row[0]) if row and row[0] is not None else None


def station_description(station: str, lang: str) -> str | None:
    """The saved description in that language, or None."""
    with _db() as conn:
        row = conn.execute(
            "SELECT description FROM station_descriptions WHERE station = ? AND lang = ?",
            (station, lang),
        ).fetchone()
    return row[0] if row else None


def set_station_elevation(station: str, elevation_m: float) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT INTO station_info (station, elevation_m) VALUES (?, ?) "
            "ON CONFLICT(station) DO UPDATE SET elevation_m = excluded.elevation_m",
            (station, elevation_m),
        )


def set_station_description(station: str, lang: str, text: str, model: str) -> None:
    with _db() as conn:
        conn.execute("INSERT OR REPLACE INTO station_descriptions VALUES (?, ?, ?, ?)",
                     (station, lang, text, model))


def prune(before: int) -> None:
    """Delete everything older than `before` (observation or valid time)."""
    with _db() as conn:
        conn.execute("DELETE FROM observations WHERE obs_time < ?", (before,))
        conn.execute("DELETE FROM forecasts WHERE valid < ?", (before,))
        conn.execute("DELETE FROM obs_values WHERE obs_time < ?", (before,))
        conn.execute("DELETE FROM fc_values WHERE valid < ?", (before,))
