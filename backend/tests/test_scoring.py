from __future__ import annotations

import unittest

from helpers import HOUR

from modelcheck import config
from modelcheck.engine import scoring
from modelcheck.storage import store
from modelcheck.storage.store import Observation


def _pairs(n: int, fc: float, obs: float) -> list[store.Pair]:
    return [store.Pair("om_a", 6.0, fc, 90.0, None, obs, 90.0, None, i * HOUR) for i in range(n)]


class WindScoreTest(unittest.TestCase):
    def test_the_turn_wraps_round_north(self) -> None:
        self.assertEqual(abs(scoring.direction_turn(350, 10)), 20)
        self.assertEqual(abs(scoring.direction_turn(10, 190)), 180)

    def test_direction_turn_is_positive_clockwise(self) -> None:
        self.assertEqual(scoring.direction_turn(100, 90), 10)  # forecast veered
        self.assertEqual(scoring.direction_turn(80, 90), -10)  # forecast backed
        self.assertEqual(scoring.direction_turn(10, 350), 20)  # across north
        self.assertEqual(scoring.direction_turn(350, 10), -20)

    def test_wind_scores_carry_the_mean_turn(self) -> None:
        pairs = [store.Pair("om_a", 6.0, 10, 100.0, None, 10, 90.0, None, i * HOUR)
                 for i in range(config.MIN_OBS_FOR_SCORE)]
        cell = scoring.score(pairs, ["om_a"])[0]["models"][0]
        self.assertEqual((cell["dir_mae_deg"], cell["dir_bias_deg"]), (10.0, 10.0))

    def test_buckets(self) -> None:
        self.assertEqual(scoring.bucket_of(0.5), 0)
        self.assertEqual(scoring.bucket_of(24), 1)
        self.assertEqual(scoring.bucket_of(191.9), 7)
        self.assertIsNone(scoring.bucket_of(192))

    def test_too_few_hours_give_no_numbers(self) -> None:
        cell = scoring.score(_pairs(config.MIN_OBS_FOR_SCORE - 1, 10, 8), ["om_a"])[0]["models"][0]
        self.assertEqual(cell["status"], scoring.STATUS_NOT_ENOUGH)
        self.assertNotIn("mae_kn", cell)

    def test_a_model_without_pairs_still_gets_a_row(self) -> None:
        rows = scoring.score(_pairs(config.MIN_OBS_FOR_SCORE, 10, 8), ["om_a", "om_weathernext3"])[0]["models"]
        self.assertEqual([r["model"] for r in rows], ["om_a", "om_weathernext3"])
        self.assertEqual(rows[1]["n_obs"], 0)
        self.assertEqual(rows[1]["status"], scoring.STATUS_NOT_ENOUGH)

    def test_bias_is_forecast_minus_measured(self) -> None:
        cell = scoring.score(_pairs(config.MIN_OBS_FOR_SCORE, 10, 8), ["om_a"])[0]["models"][0]
        self.assertEqual(cell["bias_kn"], 2.0)
        self.assertEqual(cell["mae_kn"], 2.0)
        self.assertEqual(cell["dir_mae_deg"], 0.0)

    def test_skill_against_persistence(self) -> None:
        # The wind alternates 10 / 12 kn every hour. A forecast made 25 h
        # before is always 1 kn off; persistence (the value 25 h before, the
        # other one of the pair) always 2 kn: skill +50 %.
        measured = {h * HOUR: Observation("LDRI", h * HOUR, 10.0 + (h % 2) * 2, None, None)
                    for h in range(-30, 60)}
        pairs = [store.Pair("om_a", 25.0, measured[h * HOUR].wspd + 1, None, None,
                            measured[h * HOUR].wspd, None, None, h * HOUR) for h in range(0, 48)]
        row = scoring.score(pairs, ["om_a"], measured)[1]["models"][0]
        self.assertEqual(row["sci"]["skill"], 0.5)
        self.assertEqual((row["sci"]["mae"], row["sci"]["bias"], row["rank"]), (1.0, 1.0, 1))


class ValueScoreTest(unittest.TestCase):
    def test_value_scores_have_bias_and_direction_has_none(self) -> None:
        n = config.MIN_OBS_FOR_SCORE
        pairs = [store.ValuePair("wm_a", 6.0, 2.0, 1.5, i * HOUR) for i in range(n)]
        cell = scoring.score_values(pairs, ["wm_a"], "scalar")[0]["models"][0]
        self.assertEqual((cell["bias"], cell["mae"]), (0.5, 0.5))
        # Forecast 350°, measured 10°: 20° off, counter-clockwise (backed).
        dirs = [store.ValuePair("wm_a", 6.0, 350.0, 10.0, i * HOUR) for i in range(n)]
        cell = scoring.score_values(dirs, ["wm_a"], "direction")[0]["models"][0]
        self.assertEqual((cell["bias"], cell["mae"]), (-20.0, 20.0))

    def test_gust_pairs_need_both_gusts(self) -> None:
        pairs = [store.Pair("om_a", 6.0, 10, 90, 15.0, 8, 90, 18.0, 0),
                 store.Pair("om_a", 6.0, 10, 90, None, 8, 90, 18.0, HOUR)]
        self.assertEqual([(p.fc, p.obs) for p in scoring.gust_pairs(pairs)], [(15.0, 18.0)])
