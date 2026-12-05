from __future__ import annotations

import unittest

from helpers import HOUR

from modelcheck.collect.sources import ndbc
from modelcheck.storage import store


class NdbcLineTest(unittest.TestCase):
    def test_height_factor(self) -> None:
        self.assertAlmostEqual(ndbc.height_factor(10.0), 1.0)
        self.assertAlmostEqual(ndbc.height_factor(4.1), 1.09, places=2)

    def test_line_is_read_in_knots_at_ten_metres(self) -> None:
        line = "2026 12 04 12 00  90 10.0 12.0    MM    MM    MM  MM 1012.5"
        o = ndbc.parse_ndbc_line("42058", line, 1.0)
        assert o is not None
        self.assertEqual(o.obs_time % 3600, 0)
        self.assertEqual((o.wdir, o.wspd, o.gust), (90.0, 19.4, 23.3))
        raised = ndbc.parse_ndbc_line("42058", line, ndbc.height_factor(4.1))
        assert raised is not None
        self.assertGreater(raised.wspd, o.wspd)

    def test_headers_and_missing_wind_are_skipped(self) -> None:
        self.assertIsNone(ndbc.parse_ndbc_line("x", "#YY  MM DD hh mm WDIR WSPD GST", 1.0))
        self.assertIsNone(ndbc.parse_ndbc_line("x", "2026 12 04 12 00 MM MM MM", 1.0))

    def test_line_gives_waves_pressure_and_temperatures(self) -> None:
        line = ("2026 12 04 12 00  90 10.0 12.0 1.8 9.0 6.2 75 1012.5 27.1 28.4 22.0"
                "  MM MM MM")
        got = {v.var: v.value for v in ndbc.ndbc_values("42058", line)}
        self.assertEqual(got, {"wave_height": 1.8, "wave_period": 6.2, "wave_direction": 75.0,
                               "pressure": 1012.5, "temperature": 27.1, "water_temp": 28.4,
                               "dewpoint": 22.0})

    def test_waves_take_the_reading_nearest_the_hour(self) -> None:
        values = [store.ObsValue("x", 13 * HOUR - 600, "wave_height", 1.6),  # 12:50
                  store.ObsValue("x", 13 * HOUR + 1200, "wave_height", 1.4),  # 13:20
                  store.ObsValue("x", 13 * HOUR + 300, "wave_height", 1.5)]  # 13:05
        got = ndbc.nearest_to_the_hour(values)
        self.assertEqual([(v.obs_time, v.value) for v in got], [(13 * HOUR, 1.5)])


class NdbcHeightTest(unittest.TestCase):
    def test_height_is_site_elevation_plus_anemometer(self) -> None:
        page = ("<b>Site elevation:</b> 30.5 m above mean sea level<br>"
                "<b>Anemometer height:</b> 19.8 m above site elevation")
        self.assertAlmostEqual(ndbc.parse_ndbc_height(page) or 0.0, 50.3)
        self.assertEqual(ndbc.parse_ndbc_site_elevation(page), 30.5)
        self.assertIsNone(ndbc.parse_ndbc_height("<p>no data</p>"))

    def test_platform_wind_is_reduced_to_ten_metres(self) -> None:
        self.assertLess(ndbc.height_factor(50.0), 1.0)
