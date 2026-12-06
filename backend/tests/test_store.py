from __future__ import annotations

import time

from helpers import HOUR, StoreTestCase

from modelcheck.storage import store
from modelcheck.storage.store import Forecast, Observation


def _forecast(issued: int, valid: int) -> Forecast:
    return Forecast("LDRI", "om_a", issued, valid, (valid - issued) / HOUR, 9.0, None, None, "archive")


class FairComparisonTest(StoreTestCase):
    def test_only_forecasts_issued_before_the_observation_count(self) -> None:
        obs_t = 100 * HOUR
        store.insert_observations([Observation("LDRI", obs_t, 8.0, 90.0, None)])
        store.insert_forecasts([_forecast(90 * HOUR, obs_t), _forecast(obs_t + 60, obs_t)])
        pairs = store.pairs("LDRI", 0, 200 * HOUR)
        self.assertEqual([p.lead_h for p in pairs], [10.0])

    def test_half_hour_reports_are_not_matched(self) -> None:
        store.insert_observations([Observation("LDRI", 100 * HOUR + 1800, 8.0, None, None)])
        store.insert_forecasts([_forecast(90 * HOUR, 100 * HOUR), _forecast(90 * HOUR, 101 * HOUR)])
        self.assertEqual(store.pairs("LDRI", 0, 200 * HOUR), [])

    def test_stored_values_are_matched(self) -> None:
        now = int(time.time()) - 2 * HOUR
        hour = now - now % HOUR
        store.insert_obs_values([store.ObsValue("42058", hour, "wave_height", 1.6)])
        store.insert_fc_values([store.FcValue("42058", "wm_ecmwf_wam", hour - 6 * HOUR, hour,
                                              6.0, "wave_height", 1.9, "archive")])
        pairs = store.value_pairs("42058", "wave_height", 0, now + HOUR)
        self.assertEqual([(p.fc, p.obs) for p in pairs], [(1.9, 1.6)])


class TrackedStoreTest(StoreTestCase):
    def test_first_view_tracks_later_views_only_touch(self) -> None:
        self.assertTrue(store.touch_tracked("LDSP", 100))
        self.assertFalse(store.touch_tracked("LDSP", 200))
        self.assertEqual(store.tracked(), [("LDSP", 200)])

    def test_stale_and_surplus_stations_are_dropped(self) -> None:
        for i, sid in enumerate(["A", "B", "C", "D"]):
            store.touch_tracked(sid, 1000 + i)
        dropped = store.untrack(stale_before=1001, keep_most=2)
        self.assertEqual(sorted(dropped), ["A", "B"])
        self.assertEqual([s for s, _ in store.tracked()], ["D", "C"])

    def test_measurement_times_count_every_quantity(self) -> None:
        # A wave buoy without an anemometer has no wind rows, only values.
        store.insert_obs_values([store.ObsValue("WAVE", 5 * HOUR, "wave_height", 1.2)])
        store.insert_observations([Observation("WAVE", 7 * HOUR, 8.0, None, None)])
        self.assertEqual(store.observation_times("WAVE", 0), [5 * HOUR, 7 * HOUR])
        self.assertEqual(store.first_observation("WAVE"), 5 * HOUR)
        self.assertIsNone(store.first_observation("NONE"))

    def test_heights_are_stored(self) -> None:
        store.set_station_height("42058", 4.1)
        self.assertEqual(store.station_heights(), {"42058": 4.1})


class AddedColumnsTest(StoreTestCase):
    def test_an_older_database_gets_the_token_split(self) -> None:
        # The table as it was before the split, with a day already counted.
        with store._db() as conn:  # pyright: ignore[reportPrivateUsage]
            conn.execute("DROP TABLE llm_usage")
            conn.execute("CREATE TABLE llm_usage (day TEXT PRIMARY KEY, requests INTEGER NOT NULL, "
                         "tokens INTEGER NOT NULL)")
            conn.execute("INSERT INTO llm_usage VALUES ('2026-12-01', 3, 24000)")
        store.init_db()
        store.add_llm_usage("2026-12-01", store.LlmUsage(9000, 2000, 4000, 3000))
        with store._db() as conn:  # pyright: ignore[reportPrivateUsage]
            row = conn.execute("SELECT * FROM llm_usage").fetchone()
        self.assertEqual(row, ("2026-12-01", 4, 33000, 2000, 4000, 3000))
