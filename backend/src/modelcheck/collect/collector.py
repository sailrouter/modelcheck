"""Background collection for the tracked stations, plus loading on demand.

There are thousands of stations, far too many to collect for all of them.
Only "tracked" stations are collected continuously (measurements every
30 min, forecasts every 3 h). A station becomes tracked when someone opens
it: that queues an activation, which reads an NDBC station's anemometer
height, loads its last week of reports and past forecasts (Open-Meteo
Previous Runs, lead day 0 to 7, and WeatherNext 3's past days), and saves
its latest forecasts. Stations unseen for TRACKED_EXPIRY_DAYS, or beyond
TRACKED_MAX, stop being collected.

A restart loads nothing: the stored data stays, and the regular turns
carry on (the forecast turn at its usual time after the last one in the
database). Gaps, from the server being down or a source failing, are
filled when someone opens the station: missing_since() finds them and a
catch-up run loads just that stretch.

One worker thread does everything in turn, so the progress bar always
shows exactly one run. A failing source is logged and retried at its next
turn; it never stops the loop or the web server.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable

from modelcheck import config
from modelcheck.collect import progress
from modelcheck.collect.sources import copernicus, metar, ndbc, open_meteo
from modelcheck.collect.sources.batch import SOURCE_ARCHIVE, FcBatch, ObsBatch
from modelcheck.engine.catalogue import (
    CURATED,
    SOURCE_COPERNICUS,
    SOURCE_NDBC,
    Station,
    marine_models_for,
    measures_marine,
    models_for,
    station,
)
from modelcheck.storage import store

logger = logging.getLogger("modelcheck")

# Run names shown by the page's progress bar (codes; app.js has the text).
PHASE_OBSERVATIONS = "observations"
PHASE_FORECASTS = "forecasts"
PHASE_ACTIVATE = "activate"
PHASE_CATCHUP = "catchup"
LOAD_STEPS = 3
# What the current step does, shown under the progress bar before the station.
# (codes; the page writes them out in its language, step.<code>).
STEP_HEIGHT = "height"
STEP_MEASUREMENTS = "measurements"
STEP_PAST_FORECASTS = "past_forecasts"
STEP_LATEST_FORECASTS = "latest_forecasts"

# Stations waiting for a load, (station id, phase), fed by request_load();
# `_queued` holds the ids waiting or loading, so a station is queued once.
_loads: queue.Queue[tuple[str, str]] = queue.Queue()
_queued: set[str] = set()
_queued_lock = threading.Lock()


def request_load(station_id: str, phase: str) -> bool:
    """Queue a station's load (activation or catch-up); False when it is
    already waiting or loading."""
    with _queued_lock:
        if station_id in _queued:
            return False
        _queued.add(station_id)
    _loads.put((station_id, phase))
    return True


def _first_hole(points: list[int], now: int) -> int | None:
    """Start of the first gap longer than CATCHUP_OBS_GAP_S between the
    sorted times, or between the last one and now."""
    for start, end in zip(points, [*points[1:], now], strict=True):
        if end - start > config.CATCHUP_OBS_GAP_S:
            return start
    return None


def missing_since(s: Station, now: int) -> int | None:
    """Start of the oldest stretch the station lacks, or None.

    Only holes since its last load count: one the source cannot fill (a
    24-hour NDBC record, a silent airport) is tried once, not at every open.
    A Copernicus platform delivers up to COPERNICUS_DELAY_S late, so its
    newest hours are not a hole yet. Forecasts count as missing when none
    was saved for CATCHUP_FORECAST_GAP_S."""
    window = now - config.METAR_BACKFILL_HOURS * 3600
    loaded = store.loaded_at(s.id)
    if loaded is None:
        return window  # never completely loaded (or the last load failed): the whole week
    since = max(window, loaded)
    points = sorted({since, *store.observation_times(s.id, since)})
    delay = config.COPERNICUS_DELAY_S if s.source == SOURCE_COPERNICUS else 0
    starts = [_first_hole(points, now - delay)]
    last_fc = store.last_forecast_issued(s.id, SOURCE_ARCHIVE)
    if last_fc is None or now - last_fc > config.CATCHUP_FORECAST_GAP_S:
        starts.append(window if last_fc is None else max(window, last_fc))
    found = [t for t in starts if t is not None]
    return min(found) if found else None


def tracked_stations() -> list[Station]:
    out = []
    for sid, _seen in store.tracked():
        s = station(sid)
        if s is not None:
            out.append(s)
    return out


def height_of(s: Station) -> float:
    """The anemometer height to use: read from the station page, else the default."""
    return store.station_heights().get(s.id, s.height_m)


def _station_label(s: Station) -> str:
    return f"{s.name} ({s.id})"


# --- One station --------------------------------------------------------------


def _fetch_station(s: Station, hours: int, now: int) -> ObsBatch | None:
    """One station's recent reports, or None when the source failed; a
    failure is logged and skipped so it never holds up the others."""
    try:
        if s.source == SOURCE_NDBC:
            return ndbc.fetch_ndbc(s, hours, now, height_of(s))
        if s.source == SOURCE_COPERNICUS:
            batch = copernicus.fetch_copernicus(s, hours, now, height_of(s))
            _remember_height(s, batch.height_m)
            return batch
        return metar.fetch_metar([s.id], hours)
    except Exception:
        logger.exception("observations %s failed; retrying at the next turn", s.id)
        return None


def _remember_height(s: Station, height_m: float | None) -> None:
    """Store an anemometer height found in the data when it is new or has changed."""
    if height_m is not None and store.station_heights().get(s.id) != height_m:
        store.set_station_height(s.id, height_m)
        logger.info("height %s: %.1f m above the sea", s.id, height_m)


def _save_observations(batch: ObsBatch) -> int:
    """Store measured wind and the other measured values; new wind rows."""
    store.insert_obs_values(batch.values)
    return store.insert_observations(batch.wind)


def _save_forecasts(batch: FcBatch) -> int:
    """Store wind forecasts and the other forecast values; new rows in all."""
    return store.insert_forecasts(batch.wind) + store.insert_fc_values(batch.values)


def _station_forecasts(s: Station, issued: int) -> int | None:
    """One station's latest forecasts (new rows), or None when the request
    failed; a failure (Open-Meteo answers 503 at busy moments) is logged and
    skipped so the other stations still run."""
    try:
        batch = open_meteo.fetch_forecasts(s, models_for(s), issued)
        if measures_marine(s):
            batch.values.extend(open_meteo.fetch_marine(s, marine_models_for(s), issued))
        return _save_forecasts(batch)
    except Exception:
        logger.exception("forecasts %s failed; retrying at the next turn", s.id)
        return None


def _station_backfill(s: Station, days: int, now: int) -> bool:
    """What the models had forecast for the past `days`; False when a
    request failed (the station's next opening tries again)."""
    try:
        models = models_for(s)
        batch = open_meteo.fetch_previous_runs(s, models, days)
        batch.extend(open_meteo.fetch_ensemble_past(s, models, days, now))
        if measures_marine(s):
            batch.extend(open_meteo.fetch_previous_runs(s, marine_models_for(s), days))
        logger.info("backfill %s: %d past-forecast rows", s.id, _save_forecasts(batch))
    except Exception:
        logger.exception("backfill %s failed; tried again when the station is next opened", s.id)
        return False
    return True


def _read_height(s: Station) -> None:
    """Store an NDBC station's anemometer height and site elevation (once),
    both from its station page."""
    if s.source != SOURCE_NDBC or s.id in store.station_heights():
        return
    try:
        page = ndbc.fetch_ndbc_page(s.id)
    except Exception:
        logger.exception("station page %s could not be read; using %.1f m", s.id, s.height_m)
        return
    height = ndbc.parse_ndbc_height(page)
    if height is not None:
        store.set_station_height(s.id, height)
        logger.info("height %s: %.1f m above the sea", s.id, height)
    elevation = ndbc.parse_ndbc_site_elevation(page)
    if elevation is not None:
        store.set_station_elevation(s.id, elevation)


# --- Runs over several stations --------------------------------------------------


def collect_observations(stations: list[Station], hours: int) -> int:
    """Every given station's reports, one progress step per station."""
    now = int(time.time())
    batch = ObsBatch()
    for s in stations:
        progress.working_on(STEP_MEASUREMENTS, _station_label(s))
        got = _fetch_station(s, hours, now)
        if got is not None:
            batch.extend(got)
        progress.step()
    added = _save_observations(batch)
    logger.info("observations: %d fetched, %d new", len(batch.wind), added)
    return added


def collect_forecasts(stations: list[Station], issued: int) -> int:
    """Every given station's latest forecasts, one progress step per station."""
    added = 0
    for s in stations:
        progress.working_on(STEP_LATEST_FORECASTS, _station_label(s))
        added += _station_forecasts(s, issued) or 0
        progress.step()
    logger.info("forecasts: %d new rows", added)
    return added


def load_hours(s: Station, now: int) -> int:
    """Hours to load: from the start of what is missing (a whole week for a
    station never loaded), plus one so the hour of the hole itself is in."""
    start = missing_since(s, now)
    if start is None:
        start = now - config.METAR_BACKFILL_HOURS * 3600
    return min(config.METAR_BACKFILL_HOURS, -(-(now - start) // 3600) + 1)


def load_station(s: Station) -> None:
    """Load what the station lacks, in LOAD_STEPS steps: its anemometer
    height (NDBC, once), its reports, its past and latest forecasts. A new
    station gets its last week; a known one only the stretch it misses."""
    now = int(time.time())
    hours = load_hours(s, now)
    label = _station_label(s)
    progress.working_on(STEP_HEIGHT, label)
    _read_height(s)
    progress.step()
    progress.working_on(STEP_MEASUREMENTS, label)
    obs = _fetch_station(s, hours, now)
    if obs is not None:
        _save_observations(obs)
    progress.step()
    if obs is not None and _is_silent(s, now):
        return
    progress.working_on(STEP_PAST_FORECASTS, label)
    past_ok = _station_backfill(s, max(1, -(-hours // 24)), now)
    latest_ok = _station_forecasts(s, now) is not None
    progress.step()
    _record_load(s, now, hours, obs is not None and past_ok and latest_ok)


def _is_silent(s: Station, now: int) -> bool:
    """No measurement stored for the whole past week (the source answered,
    with nothing): mark the station silent, so it is untracked and hidden;
    its forecasts are not worth loading."""
    week = now - config.METAR_BACKFILL_HOURS * 3600
    if store.observation_times(s.id, week):
        return False
    store.mark_silent(s.id, now)
    logger.info("silent %s: no measurements in the last week; untracked and hidden", s.id)
    return True


def _record_load(s: Station, now: int, hours: int, complete: bool) -> None:
    """Only a complete load counts; after a failed step the station counts
    as never loaded, so its next opening loads the whole week again
    (rows already stored are skipped)."""
    if complete:
        store.set_loaded(s.id, now)
        logger.info("loaded %s: last %d hours", s.id, hours)
    else:
        store.clear_loaded(s.id)
        logger.warning("load %s incomplete; tried again when the station is next opened", s.id)


# --- The loop ----------------------------------------------------------------------


def _run_safely(phase: str, steps: int, job: Callable[[], object]) -> None:
    """Run one collection job under the progress bar, logging any failure
    instead of raising; the bar always ends, even after a failure."""
    progress.start(phase, steps)
    try:
        job()
    except Exception:
        logger.exception("%s failed; retrying at its next turn", phase)
    finally:
        progress.finish()


def _forecast_turn() -> None:
    now = int(time.time())
    collect_forecasts(tracked_stations(), now)
    store.prune(now - config.RETENTION_DAYS * 86400)
    dropped = store.untrack(now - config.TRACKED_EXPIRY_DAYS * 86400, config.TRACKED_MAX)
    if dropped:
        logger.info("no longer tracked (unseen or over the limit): %s", ", ".join(dropped))


def _observation_turn() -> None:
    collect_observations(tracked_stations(), config.METAR_RECENT_HOURS)


def _run_load(station_id: str, phase: str) -> None:
    try:
        s = station(station_id)
        if s is not None:
            _run_safely(phase, LOAD_STEPS, _Load(s))
    finally:
        with _queued_lock:
            _queued.discard(station_id)


class _Load:
    """Callable job for one station's load."""

    def __init__(self, s: Station) -> None:
        self.station = s

    def __call__(self) -> None:
        load_station(self.station)


def _wait_for_work(stop: threading.Event, until: float) -> tuple[str, str] | None:
    """Wait for a load request until `until`; None on timeout or stop."""
    while not stop.is_set():
        timeout = until - time.time()
        if timeout <= 0:
            return None
        try:
            return _loads.get(timeout=min(timeout, 1.0))
        except queue.Empty:
            continue
    return None


def _first_forecast_turn(now: float) -> float:
    """When the first forecast turn is due: its usual interval after the
    last forecasts in the database, but never right at the start (an
    overdue turn waits as long as the first measurement turn)."""
    earliest = now + config.OBS_INTERVAL_S
    last = store.last_forecast_issued(None, SOURCE_ARCHIVE)
    return earliest if last is None else max(earliest, last + config.FORECAST_INTERVAL_S)


def run_forever(stop: threading.Event) -> None:
    """The collection loop; returns when `stop` is set.

    A start loads nothing: the first measurement turn comes after its
    interval, the first forecast turn on its usual schedule."""
    now = time.time()
    store.seed_tracked([s.id for s in CURATED], int(now))
    next_obs = now + config.OBS_INTERVAL_S
    next_fc = _first_forecast_turn(now)
    while not stop.is_set():
        now = time.time()
        if now >= next_obs:
            _run_safely(PHASE_OBSERVATIONS, len(store.tracked()), _observation_turn)
            next_obs = now + config.OBS_INTERVAL_S
        if now >= next_fc:
            _run_safely(PHASE_FORECASTS, len(store.tracked()), _forecast_turn)
            next_fc = now + config.FORECAST_INTERVAL_S
        requested = _wait_for_work(stop, min(next_obs, next_fc))
        if requested is not None:
            _run_load(*requested)


def start() -> threading.Event:
    """Start the loop in a daemon thread; set the returned event to stop it."""
    stop = threading.Event()
    threading.Thread(target=run_forever, args=(stop,), name="collector", daemon=True).start()
    return stop
