from __future__ import annotations

import unittest

from helpers import HOUR

from modelcheck.collect.sources import hourly
from modelcheck.storage import store


class HourlyTest(unittest.TestCase):
    def test_height_factor(self) -> None:
        self.assertAlmostEqual(hourly.height_factor(10.0), 1.0)
        self.assertAlmostEqual(hourly.height_factor(4.1), 1.09, places=2)

    def test_platform_wind_is_reduced_to_ten_metres(self) -> None:
        self.assertLess(hourly.height_factor(50.0), 1.0)

    def test_the_reading_nearest_the_hour_is_kept(self) -> None:
        values = [store.ObsValue("x", 13 * HOUR - 600, "wave_height", 1.6),  # 12:50
                  store.ObsValue("x", 13 * HOUR + 1200, "wave_height", 1.4),  # 13:20
                  store.ObsValue("x", 13 * HOUR + 300, "wave_height", 1.5)]  # 13:05
        got = hourly.nearest_to_the_hour(values)
        self.assertEqual([(v.obs_time, v.value) for v in got], [(13 * HOUR, 1.5)])
