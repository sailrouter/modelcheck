from __future__ import annotations

import time
import unittest
from dataclasses import replace

from helpers import HOUR, STATION, StoreTestCase, empty_get_json, failing_get_json

from modelcheck import config
from modelcheck.collect import collector, progress
from modelcheck.collect.sources import web
from modelcheck.collect.sources.batch import SOURCE_ARCHIVE
from modelcheck.engine.catalogue import SOURCE_COPERNICUS, station
from modelcheck.service import stations
from modelcheck.storage import store
from modelcheck.storage.store import Forecast, Observation


def _complete(sid: str, now: int, start: int, skip: range | None = None) -> None:
    """Hourly observations from `start` to now (except `skip` hours) and a
    forecast run issued an hour ago."""
    hours = range(start // HOUR, now // HOUR + 1)
    store.insert_observations([Observation(sid, h * HOUR, 9.0, None, None) for h in hours
                               if skip is None or h not in skip])
    store.insert_forecasts([Forecast(sid, "om_a", now - HOUR, now + HOUR, 2.0, 9.0, None, None,
                                     SOURCE_ARCHIVE)])


class MissingDataTest(StoreTestCase):
    def tearDown(self) -> None:
        with collector._queued_lock:  # pyright: ignore[reportPrivateUsage]
            collector._queued.clear()  # pyright: ignore[reportPrivateUsage]

    def test_a_complete_station_misses_nothing(self) -> None:
        s = station("LDSP")
        assert s is not None
        now = int(time.time())
        store.set_loaded("LDSP", now - 3 * 86400)
        _complete("LDSP", now, now - 3 * 86400)
        self.assertIsNone(collector.missing_since(s, now))

    def test_a_hole_since_the_last_load_is_filled(self) -> None:
        s = station("LDSP")
        assert s is not None
        now = int(time.time())
        store.set_loaded("LDSP", now - 3 * 86400)
        hole = range(now // HOUR - 30, now // HOUR - 20)  # the server was off for ten hours
        _complete("LDSP", now, now - 3 * 86400, hole)
        self.assertEqual(collector.missing_since(s, now), (hole.start - 1) * HOUR)
        self.assertEqual(collector.load_hours(s, now), 33)

    def test_a_hole_before_the_last_load_is_not_tried_again(self) -> None:
        s = station("LDSP")
        assert s is not None
        now = int(time.time())
        hole = range(now // HOUR - 30, now // HOUR - 20)
        _complete("LDSP", now, now - 3 * 86400, hole)
        store.set_loaded("LDSP", (hole.stop - 1) * HOUR)
        self.assertIsNone(collector.missing_since(s, now))

    def test_a_station_never_loaded_misses_the_whole_week(self) -> None:
        s = station("LDSP")
        assert s is not None
        now = int(time.time())
        _complete("LDSP", now, now - 8 * 86400)
        self.assertEqual(collector.missing_since(s, now), now - config.METAR_BACKFILL_HOURS * HOUR)

    def test_a_late_copernicus_day_is_no_hole_yet(self) -> None:
        s = replace(STATION, id="CMTEST", source=SOURCE_COPERNICUS)
        now = int(time.time())
        store.set_loaded(s.id, now - 3 * 86400)
        # Measurements end 20 h ago: within the platform's delivery delay.
        _complete(s.id, now - 20 * HOUR, now - 3 * 86400)
        store.insert_forecasts([Forecast(s.id, "om_a", now - HOUR, now + HOUR, 2.0, 9.0, None, None,
                                         SOURCE_ARCHIVE)])
        self.assertIsNone(collector.missing_since(s, now))
        self.assertIsNotNone(collector.missing_since(replace(s, source="metar"), now))

    def test_stale_forecasts_count_as_missing(self) -> None:
        s = station("LDSP")
        assert s is not None
        now = int(time.time())
        store.set_loaded("LDSP", now - 86400)
        store.insert_observations([Observation("LDSP", h * HOUR, 9.0, None, None)
                                   for h in range((now - 86400) // HOUR, now // HOUR + 1)])
        store.insert_forecasts([Forecast("LDSP", "om_a", now - 10 * HOUR, now, 10.0, 9.0, None,
                                         None, SOURCE_ARCHIVE)])
        self.assertEqual(collector.missing_since(s, now), now - 10 * HOUR)


class LoadTest(StoreTestCase):
    def test_a_station_without_measurements_goes_silent(self) -> None:
        s = station("LDSP")
        assert s is not None
        store.touch_tracked("LDSP", int(time.time()))
        original = web.get_json
        web.get_json = empty_get_json  # aviationweather.gov: nothing for a week
        try:
            collector.load_station(s)
        finally:
            web.get_json = original
        self.assertNotIn("LDSP", [sid for sid, _ in store.tracked()])
        self.assertNotIn("LDSP", [x["id"] for x in stations.stations_body()["stations"]])
        self.assertTrue(stations.station_body(s)["silent"])
        body = stations.track_body(s)  # opening it again does not track it again
        self.assertEqual((body["tracked"], body["loading"]), (False, False))

    def test_a_failed_load_is_not_recorded(self) -> None:
        s = station("PKMR")
        assert s is not None
        store.set_loaded("PKMR", 100)
        original = web.get_json
        web.get_json = failing_get_json
        try:
            collector.load_station(s)
        finally:
            web.get_json = original
        self.assertIsNone(store.loaded_at("PKMR"))


def _failing_job() -> None:
    raise RuntimeError("Open-Meteo answered 503")


class ProgressTest(unittest.TestCase):
    def test_a_run_counts_its_steps_and_ends(self) -> None:
        progress.start("forecasts", 2)
        progress.working_on(collector.STEP_LATEST_FORECASTS, "Buoy, San Juan (41053)")
        progress.step()
        snap = progress.snapshot()
        self.assertTrue(snap["busy"])
        self.assertEqual((snap["done"], snap["total"]), (1, 2))
        self.assertEqual((snap["step"], snap["current"]), ("latest_forecasts", "Buoy, San Juan (41053)"))
        progress.finish()
        snap = progress.snapshot()
        self.assertFalse(snap["busy"])
        self.assertGreater(snap["finished_at"], 0)

    def test_the_bar_ends_even_when_the_job_fails(self) -> None:
        collector._run_safely("forecasts", 3, _failing_job)  # pyright: ignore[reportPrivateUsage]
        self.assertFalse(progress.snapshot()["busy"])
