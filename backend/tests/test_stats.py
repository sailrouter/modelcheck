from __future__ import annotations

import unittest

from helpers import HOUR

from modelcheck.engine import stats


class StatsTest(unittest.TestCase):
    def test_correlated_hours_widen_the_interval(self) -> None:
        # Same values, once shuffled (independent), once as a smooth run:
        # the smooth run must claim less certainty.
        smooth = [float(i) for i in range(48)]
        shuffled = [float((i * 17) % 48) for i in range(48)]
        _m1, wide = stats.mean_ci(smooth)
        _m2, narrow = stats.mean_ci(shuffled)
        assert wide is not None and narrow is not None
        self.assertGreater(wide, narrow)

    def test_pearson(self) -> None:
        self.assertAlmostEqual(stats.pearson([1, 2, 3, 4], [2, 4, 6, 8]) or 0.0, 1.0)
        self.assertIsNone(stats.pearson([1, 1, 1], [1, 2, 3]))

    def test_a_clearly_better_model_ranks_first_and_equal_ones_share(self) -> None:
        hours = range(0, 48 * HOUR, HOUR)
        good = {h: 1.0 + 0.1 * ((h // HOUR) % 3) for h in hours}
        twin = {h: 1.0 + 0.1 * ((h // HOUR + 1) % 3) for h in hours}
        bad = {h: 3.0 + 0.1 * ((h // HOUR) % 3) for h in hours}
        ranks = stats.shared_ranks({"good": good, "twin": twin, "bad": bad})
        self.assertEqual((ranks["good"], ranks["twin"], ranks["bad"]), (1, 1, 3))
