from __future__ import annotations

import unittest

from modelcheck.collect.sources import metar


class MetarTest(unittest.TestCase):
    def test_variable_direction_has_no_direction(self) -> None:
        o = metar.parse_metar({"icaoId": "LDRI", "obsTime": 100, "wdir": "VRB", "wspd": 3})
        assert o is not None
        self.assertIsNone(o.wdir)
        self.assertEqual(o.wspd, 3.0)

    def test_gust_and_direction_are_read(self) -> None:
        o = metar.parse_metar({"icaoId": "LDRI", "obsTime": 100, "wdir": 70, "wspd": 22, "wgst": 38})
        assert o is not None
        self.assertEqual((o.wdir, o.wspd, o.gust), (70.0, 22.0, 38.0))

    def test_report_without_wind_is_skipped(self) -> None:
        self.assertIsNone(metar.parse_metar({"icaoId": "LDRI", "obsTime": 100}))

    def test_qnh_temperature_and_dew_point(self) -> None:
        item = {"icaoId": "LDSP", "obsTime": 100, "temp": 15, "dewp": 0, "altim": 1029, "slp": None}
        got = {v.var: v.value for v in metar.metar_values(item)}
        self.assertEqual(got, {"temperature": 15.0, "dewpoint": 0.0, "pressure": 1029.0})

    def test_sea_level_pressure_is_preferred(self) -> None:
        item = {"icaoId": "KBOS", "obsTime": 100, "altim": 1026.8, "slp": 1026.5}
        got = {v.var: v.value for v in metar.metar_values(item)}
        self.assertEqual(got["pressure"], 1026.5)
