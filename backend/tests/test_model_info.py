from __future__ import annotations

import unittest

from modelcheck.engine import catalogue, model_info


class ModelInfoTest(unittest.TestCase):
    def test_every_model_has_a_provider(self) -> None:
        for m in catalogue.MODELS:
            self.assertIsNotNone(model_info.info_for(m.id), m.id)

    def test_distance_and_direction_of_the_grid_cell(self) -> None:
        km = model_info.distance_km(45.218, 14.573, 45.0, 14.75)
        self.assertAlmostEqual(km, 28.0, delta=1.0)
        # 24 km south, 14 km east: a bearing of about 150 degrees.
        self.assertEqual(model_info.compass(45.218, 14.573, 45.0, 14.75), "SSE")
