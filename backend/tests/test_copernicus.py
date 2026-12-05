"""The Copernicus Marine daily files, built here in the layout the In Situ
TAC uses: TIME in days since 1950, DEPH per level (negative above the sea),
every parameter as (TIME, DEPTH) with a _QC flag beside it."""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

import netCDF4

from modelcheck import config
from modelcheck.collect.sources import copernicus
from modelcheck.collect.sources.hourly import height_factor

# 2026-12-05 00:00 UTC in the files' time base, and as UNIX seconds.
DAY_1950 = 28097.0
MIDNIGHT = config.COPERNICUS_EPOCH_S + int(DAY_1950 * 86400)
# Three levels: the anemometer 3 m up, the sea surface, 1 m down.
DEPTHS = [-3.0, 0.0, 1.0]
EMPTY = float("nan")
# Readings at 00:00, 00:30 and 01:00, one value per level.
PARAMS: dict[str, list[list[float]]] = {
    "WSPD": [[10.0, EMPTY, EMPTY], [11.0, EMPTY, EMPTY], [12.0, EMPTY, EMPTY]],
    "VHM0": [[EMPTY, 1.2, EMPTY], [EMPTY, 1.3, EMPTY], [EMPTY, 1.4, EMPTY]],
    "VGHS": [[EMPTY, 9.9, EMPTY], [EMPTY, 9.9, EMPTY], [EMPTY, 9.9, EMPTY]],
    "VTPK": [[EMPTY, 7.0, EMPTY], [EMPTY, 7.0, EMPTY], [EMPTY, 7.0, EMPTY]],
    "TEMP": [[EMPTY, 16.5, 16.0], [EMPTY, 16.5, 16.0], [EMPTY, EMPTY, 15.0]],
}
# The 01:00 wind is flagged bad (4).
BAD_QC = {"WSPD": (2, 0)}
SPEED_UNITS = "m s-1"


def build_file(params: dict[str, list[list[float]]], speed_units: str = SPEED_UNITS) -> bytes:
    """A daily file holding `params` at 00:00, 00:30 and 01:00."""
    path = Path(tempfile.mkdtemp(prefix="modelcheck-nc-")) / "day.nc"
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("TIME", 3)
        ds.createDimension("DEPTH", len(DEPTHS))
        time_var = ds.createVariable("TIME", "f8", ("TIME",))
        time_var.units = config.COPERNICUS_TIME_UNITS
        time_var[:] = [DAY_1950, DAY_1950 + 1 / 48, DAY_1950 + 1 / 24]
        ds.createVariable("DEPH", "f4", ("DEPTH",))[:] = DEPTHS
        for code, rows in params.items():
            _add_param(ds, code, rows, speed_units)
    return path.read_bytes()


def _add_param(ds: netCDF4.Dataset, code: str, rows: list[list[float]], speed_units: str) -> None:
    var = ds.createVariable(code, "f4", ("TIME", "DEPTH"), fill_value=99999.0)
    var.units = speed_units if code == "WSPD" else "1"
    var[:] = rows
    qc = ds.createVariable(code + "_QC", "i1", ("TIME", "DEPTH"), fill_value=-127)
    qc[:] = [[-127 if math.isnan(v) else 1 for v in row] for row in rows]
    if code in BAD_QC:
        qc[BAD_QC[code]] = 4


class ParseTest(unittest.TestCase):
    def test_wind_is_brought_to_ten_metres_in_knots(self) -> None:
        batch = copernicus.parse_file("X", build_file(PARAMS), 4.0)
        self.assertEqual(batch.height_m, 3.0)
        expected = round(10.0 * config.MS_TO_KN * height_factor(3.0), 1)
        self.assertEqual([(o.obs_time, o.wspd) for o in batch.wind], [(MIDNIGHT, expected)])

    def test_the_preferred_code_and_the_level_nearest_the_surface_are_taken(self) -> None:
        values = copernicus.parse_file("X", build_file(PARAMS), 4.0).values
        got = {(v.var, v.obs_time): v.value for v in values}
        self.assertEqual(got[("wave_height", MIDNIGHT)], 1.2)  # VHM0, not VGHS
        self.assertEqual(got[("water_temp", MIDNIGHT)], 16.5)  # 0 m, not 1 m
        self.assertEqual(got[("water_temp", MIDNIGHT + 3600)], 15.0)  # 0 m empty: 1 m
        self.assertNotIn("wave_period", {v.var for v in values})  # peak period only

    def test_a_file_without_wind_gives_only_values(self) -> None:
        batch = copernicus.parse_file("X", build_file({"VHM0": PARAMS["VHM0"]}), 4.0)
        self.assertEqual((batch.wind, batch.height_m), ([], None))
        self.assertEqual(len(batch.values), 2)  # 00:00 and 01:00

    def test_unknown_wind_units_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            copernicus.parse_file("X", build_file({"WSPD": PARAMS["WSPD"]}, "knots"), 4.0)

    def test_the_days_of_a_stretch(self) -> None:
        self.assertEqual(copernicus.days_between(MIDNIGHT - 3600, MIDNIGHT + 3600), ["20261204", "20261205"])
