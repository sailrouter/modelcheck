from __future__ import annotations

import time

from helpers import HOUR, StoreTestCase, cell_get_json

from modelcheck import config
from modelcheck.collect import collector
from modelcheck.collect.sources import web
from modelcheck.engine.catalogue import station
from modelcheck.service import comparison, intelligence, stations
from modelcheck.service.errors import RATE_LIMITED, ServiceError
from modelcheck.storage import store
from modelcheck.storage.store import Forecast, Observation


class StationBodyTest(StoreTestCase):
    def test_station_models_carry_their_facts(self) -> None:
        s = station("LDRI")
        assert s is not None
        models = {m["id"]: m for m in stations.station_body(s)["models"]}
        self.assertEqual(models["om_icond2"]["resolution_km"], 2.0)
        self.assertIsNone(models["om_ecmwf"]["domain"])
        self.assertEqual((models["om_icond2"]["provider"], models["om_icond2"]["kind"]), ("dwd", "regional"))

    def test_an_airport_is_never_offered_waves(self) -> None:
        split = station("LDSP")
        assert split is not None
        body = stations.station_body(split)
        self.assertNotIn("wave_height", body["variables"])
        self.assertNotIn("wm_ecmwf_wam", [m["id"] for m in body["models"]])

    def test_cells_are_fetched_once_and_kept(self) -> None:
        s = station("LDRI")
        assert s is not None
        original = web.get_json
        web.get_json = cell_get_json
        try:
            body = stations.model_cells_body(s)
        finally:
            web.get_json = original
        cell = body["cells"]["om_ecmwf"]
        self.assertEqual((cell["compass"], cell["elevation_m"]), ("SSE", 82.0))
        self.assertIn("om_ecmwf", store.model_cells("LDRI"))  # the next call needs no request

    def test_a_short_record_is_flagged(self) -> None:
        s = station("42058")
        assert s is not None
        store.insert_observations([Observation("42058", int(time.time()) - 20 * HOUR, 9.0, None, None)])
        self.assertTrue(stations.station_body(s)["short_record"])
        store.insert_observations([Observation("42058", int(time.time()) - 5 * 86400, 9.0, None, None)])
        self.assertFalse(stations.station_body(s)["short_record"])

    def test_ndbc_site_elevation_fills_the_headline(self) -> None:
        s = station("62114")
        assert s is not None
        self.assertIsNone(stations.elevation_of(s))
        store.set_station_elevation("62114", 31.0)
        self.assertEqual(stations.elevation_of(s), 31.0)

    def test_a_saved_description_is_served_without_asking_the_model(self) -> None:
        s = station("LDSP")
        assert s is not None
        text = "Der Flughafen Split liegt an der Bucht von Kaštela."
        store.set_station_description("LDSP", "de", text, "test-model")
        self.assertEqual(intelligence.describe(s, "de", "198.51.100.1"), {"description": text})
        self.assertIsNone(stations.station_body(s, "fr")["description"])  # one per language


class TrackTest(StoreTestCase):
    def tearDown(self) -> None:
        with collector._queued_lock:  # pyright: ignore[reportPrivateUsage]
            collector._queued.clear()  # pyright: ignore[reportPrivateUsage]

    def test_a_new_station_is_queued_once(self) -> None:
        s = station("LDSP")
        assert s is not None
        self.assertTrue(stations.track_body(s)["loading"])
        self.assertFalse(stations.track_body(s)["loading"])  # still waiting

    def test_a_complete_station_loads_nothing(self) -> None:
        s = station("LDSP")
        assert s is not None
        now = int(time.time())
        store.touch_tracked("LDSP", now)
        store.set_loaded("LDSP", now - 3 * 86400)
        store.insert_observations([Observation("LDSP", h * HOUR, 9.0, None, None)
                                   for h in range((now - 3 * 86400) // HOUR, now // HOUR + 1)])
        store.insert_forecasts([Forecast("LDSP", "om_a", now - HOUR, now + HOUR, 2.0, 9.0, None, None, "archive")])
        self.assertFalse(stations.track_body(s)["loading"])

    def test_loads_are_limited_per_client(self) -> None:
        s = station("LDSP")
        assert s is not None
        for _ in range(config.OPEN_RATE_PER_MINUTE):
            stations.track_body(s, "203.0.113.5")
            with collector._queued_lock:  # pyright: ignore[reportPrivateUsage]
                collector._queued.clear()  # pyright: ignore[reportPrivateUsage]
        with self.assertRaises(ServiceError) as refused:
            stations.track_body(s, "203.0.113.5")
        self.assertEqual((refused.exception.status, refused.exception.code), (429, RATE_LIMITED))
        self.assertTrue(stations.track_body(s, "198.51.100.7")["loading"])  # another client is not affected


class ComparisonTest(StoreTestCase):
    def test_stored_values_are_offered_and_served(self) -> None:
        now = int(time.time()) - 2 * HOUR
        hour = now - now % HOUR
        store.insert_obs_values([store.ObsValue("42058", hour, "wave_height", 1.6)])
        store.insert_fc_values([store.FcValue("42058", "wm_ecmwf_wam", hour - 6 * HOUR, hour,
                                              6.0, "wave_height", 1.9, "archive")])
        buoy = station("42058")
        assert buoy is not None
        self.assertIn("wave_height", comparison.available_variables(buoy))
        body = comparison.series_body("42058", 1, 1, "wave_height")
        self.assertEqual(body["models"]["wm_ecmwf_wam"][0]["v"], 1.9)

    def test_nothing_newer_than_the_delay_is_returned(self) -> None:
        # Both younger than the one-hour delay, whatever the minute now is.
        fresh = int(time.time()) - config.PUBLIC_DELAY_S // 2
        store.insert_observations([Observation("LDRI", fresh, 8.0, None, None)])
        store.insert_forecasts([Forecast("LDRI", "om_weathernext3", fresh - 6 * HOUR, fresh,
                                         6.0, 9.0, None, None, "archive")])
        body = comparison.series_body("LDRI", 1, 1, None)
        self.assertEqual(body["observations"], [])
        self.assertEqual(body["models"], {})
        self.assertLessEqual(body["until"], int(time.time()) - config.PUBLIC_DELAY_S)

    def test_out_of_range_selections_are_clamped(self) -> None:
        self.assertEqual(comparison.bucket_index(None), 0)
        self.assertEqual(comparison.bucket_index(99), len(config.LEAD_BUCKETS_H) - 1)
        since, until = comparison.window(10_000)
        self.assertEqual(until - since, config.SCORE_WINDOW_DAYS_MAX * 86400)
        self.assertEqual(comparison.variable_of("nonsense").id, "wind")
