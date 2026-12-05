from __future__ import annotations

import unittest

from helpers import GLOBAL, HOUR, OTHER, STATION, ensemble_get_json

from modelcheck import config
from modelcheck.collect.sources import open_meteo, web
from modelcheck.engine import catalogue, variables
from modelcheck.engine.catalogue import ENDPOINT_ENSEMBLE, Model


class AnswerTest(unittest.TestCase):
    def test_multi_model_keys_are_suffixed_and_past_hours_dropped(self) -> None:
        issued = 10 * HOUR
        answer = {"hourly": {
            "time": [9 * HOUR, 11 * HOUR, 70 * HOUR],
            "wind_speed_10m_model_a": [1.0, 2.0, 3.0],
            "wind_direction_10m_model_a": [10, 20, 30],
            "wind_speed_10m_model_b": [4.0, 5.0, 6.0],
        }}
        rows = open_meteo.forecasts_from_answer(answer, STATION, [GLOBAL, OTHER], issued)
        by_model = {(r.model, r.valid): r for r in rows}
        self.assertNotIn(("om_a", 9 * HOUR), by_model)  # before it was issued
        self.assertEqual(by_model[("om_a", 11 * HOUR)].lead_h, 1.0)
        self.assertIn(("om_a", 70 * HOUR), by_model)
        self.assertNotIn(("om_b", 70 * HOUR), by_model)  # past model B's 48 h

    def test_single_model_keys_have_no_suffix(self) -> None:
        answer = {"hourly": {"time": [2 * HOUR], "wind_speed_10m": [7.0]}}
        rows = open_meteo.forecasts_from_answer(answer, STATION, [GLOBAL], HOUR)
        self.assertEqual([r.wspd for r in rows], [7.0])

    def test_marine_answer_is_read_per_model(self) -> None:
        wam = catalogue.model("wm_ecmwf_wam")
        assert wam is not None
        answer = {"hourly": {"time": [11 * HOUR], "wave_height": [1.5], "wave_period": [6.0]}}
        rows = open_meteo.values_from_answer(answer, STATION, [wam], 10 * HOUR, variables.MARINE)
        self.assertEqual({(r.var, r.value) for r in rows}, {("wave_height", 1.5), ("wave_period", 6.0)})


class PreviousRunsTest(unittest.TestCase):
    def test_previous_runs_issue_before_the_valid_time(self) -> None:
        answer = {"hourly": {"time": [100 * HOUR], "wind_speed_10m_previous_day1": [5.0]}}
        rows = open_meteo.previous_runs_from_answer(answer, STATION, [GLOBAL])
        self.assertEqual(rows[0].lead_h, 36.0)
        self.assertEqual(rows[0].issued, 64 * HOUR)

    def test_previous_runs_day_zero_is_the_plain_variable(self) -> None:
        answer = {"hourly": {
            "time": [100 * HOUR],
            "wind_speed_10m_model_a": [4.0],
            "wind_speed_10m_previous_day3_model_b": [6.0],
        }}
        rows = open_meteo.previous_runs_from_answer(answer, STATION, [GLOBAL, OTHER])
        leads = {(r.model, r.lead_h) for r in rows}
        self.assertIn(("om_a", 12.0), leads)
        # Day 3 (lead 84 h) lies past model B's 48 h horizon.
        self.assertNotIn(("om_b", 84.0), leads)

    def test_ensemble_past_hours_become_day_zero_and_future_hours_are_dropped(self) -> None:
        wn3 = Model("om_weathernext3", "WN3", "google_weathernext3_ensemble_mean",
                    ENDPOINT_ENSEMBLE, 360, None, False, 10.0)
        original = web.get_json
        web.get_json = ensemble_get_json
        try:
            batch = open_meteo.fetch_ensemble_past(STATION, [GLOBAL, wn3], 7, 100 * HOUR)
        finally:
            web.get_json = original
        self.assertEqual([(r.model, r.valid, r.lead_h) for r in batch.wind],
                         [("om_weathernext3", 90 * HOUR, 12.0)])


_CALLS: list[tuple[str, dict[str, str]]] = []


def _record_get_json(url: str, params: dict[str, str], _timeout: float = 0.0) -> dict[str, object]:
    _CALLS.append((url, params))
    return {}


class CustomerKeyTest(unittest.TestCase):
    def test_key_switches_to_the_customer_host(self) -> None:
        original_get, original_key = web.get_json, config.OPEN_METEO_API_KEY
        web.get_json = _record_get_json
        config.OPEN_METEO_API_KEY = "k"
        try:
            web.om_get("https://api.open-meteo.com/v1/forecast", {"a": "1"})
        finally:
            web.get_json, config.OPEN_METEO_API_KEY = original_get, original_key
        url, params = _CALLS[-1]
        self.assertEqual(url, "https://customer-api.open-meteo.com/v1/forecast")
        self.assertEqual(params["apikey"], "k")
