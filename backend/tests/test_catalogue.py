from __future__ import annotations

import unittest
from dataclasses import replace

from helpers import STATION

from modelcheck.engine import catalogue
from modelcheck.engine.catalogue import ENDPOINT_FORECAST, Model, covers, models_for, station


class CatalogueTest(unittest.TestCase):
    def test_regional_model_only_inside_its_domain(self) -> None:
        d2 = Model("om_icond2", "ICON-D2", "icon_d2", ENDPOINT_FORECAST, 48,
                   (44.0, 57.0, 0.0, 17.0), True, 2.0)
        split = station("LDSP")
        assert split is not None
        self.assertTrue(covers(d2, STATION))
        self.assertFalse(covers(d2, split))

    def test_caribbean_stations_get_no_european_or_fine_canadian_model(self) -> None:
        buoy = station("42058")
        assert buoy is not None
        ids = [m.id for m in models_for(buoy)]
        self.assertIn("om_weathernext3", ids)
        self.assertIn("om_gem_rdps", ids)  # Canada's 10 km model reaches the Caribbean
        self.assertNotIn("om_aladin_ce", ids)
        self.assertNotIn("om_gem_hrdps", ids)

    def test_a_model_with_areas_only_where_it_has_data(self) -> None:
        hrdps = next(m for m in catalogue.MODELS if m.id == "om_gem_hrdps")
        astoria = replace(STATION, lat=46.2, lon=-123.96)  # Columbia River mouth: inside
        boston = replace(STATION, lat=42.36, lon=-71.0)  # New England coast: inside
        san_diego = replace(STATION, lat=32.7, lon=-117.2)  # in the domain box, but no data there
        self.assertEqual([covers(hrdps, s) for s in (astoria, boston, san_diego)], [True, True, False])
        self.assertFalse(covers(hrdps, STATION))  # Rijeka: outside the domain


class WorldCatalogueTest(unittest.TestCase):
    def test_world_list_with_curated_stations_on_top(self) -> None:
        # Only stations that really report (build_stations.py): about 1,880 in December 2026,
        # 510 of them Copernicus Marine platforms.
        self.assertGreater(len(catalogue.STATIONS), 1000)
        self.assertIsNone(station("LGSY"))  # Skyros air base: publishes no METAR
        pula = station("LDPL")  # 3 km inland: dropped by the filter, kept as curated
        assert pula is not None
        self.assertEqual(pula.note, "Southern Istria, about 3 km from the sea.")
        rijeka = station("LDRI")
        assert rijeka is not None
        self.assertGreater(rijeka.coast_km, 0.0)  # taken from the world list

    def test_elevation_and_country_come_from_the_world_list(self) -> None:
        rijeka = station("LDRI")
        assert rijeka is not None
        self.assertEqual((rijeka.elevation_m, rijeka.country), (80.0, "HR"))
        buoy = station("42058")
        assert buoy is not None
        self.assertEqual(buoy.elevation_m, 0.0)

    def test_sea_areas(self) -> None:
        self.assertEqual(catalogue.region_of(43.5, 16.3), "Adriatic")
        self.assertEqual(catalogue.region_of(16.4, -63.2), "Caribbean")
        self.assertEqual(catalogue.region_of(-60.0, 0.0), catalogue.REGION_OTHER)

    def test_a_copernicus_platform_from_the_world_list(self) -> None:
        row: dict[str, object] = {
            "id": "HERAKLION", "name": "Heraklion", "lat": 35.434, "lon": 25.079, "source": "copernicus",
            "kind": "moored", "operator": "HCMR", "elevation_m": 0.0, "file": "MO_TS_MO_HERAKLION",
            "wind": False}
        s = catalogue._from_world(row)  # pyright: ignore[reportPrivateUsage]
        self.assertEqual((s.file_stem, s.has_wind, s.height_m), ("MO_TS_MO_HERAKLION", False, 4.0))
        self.assertEqual(s.map_half_span_deg, catalogue.MAP_SPAN_BUOY_DEG)
        self.assertTrue(catalogue.measures_marine(s))
        self.assertEqual(catalogue.primary_variable(s), "wave_height")
        self.assertEqual(catalogue.primary_variable(STATION), "wind")

    def test_generated_buoys_default_to_four_metres(self) -> None:
        buoys = [s for s in catalogue.STATIONS if s.kind == catalogue.KIND_BUOY]
        self.assertTrue(buoys)
        generated = [s for s in buoys if s.id not in {c.id for c in catalogue.CURATED}]
        self.assertTrue(all(s.height_m == 4.0 for s in generated))
