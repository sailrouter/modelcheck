"""Shared test data and fakes (no network anywhere in the tests)."""

from __future__ import annotations

import base64
import unittest

from modelcheck import config
from modelcheck.engine.catalogue import ENDPOINT_FORECAST, Model, Station
from modelcheck.service import ratelimit
from modelcheck.storage import store

HOUR = 3600
STATION = Station("LDRI", "Rijeka", 45.218, 14.573, "metar", "")
GLOBAL = Model("om_a", "A", "model_a", ENDPOINT_FORECAST, 72, None, True, 25.0)
OTHER = Model("om_b", "B", "model_b", ENDPOINT_FORECAST, 48, None, True, 10.0)


def basic(user: str, password: str) -> str:
    """An `Authorization: Basic …` header value."""
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


class StoreTestCase(unittest.TestCase):
    """A fresh, empty database and fresh rate limits for every test."""

    def setUp(self) -> None:
        config.DB_FILE.unlink(missing_ok=True)
        store.init_db()
        ratelimit.reset()


# --- Fake web.get_json answers -------------------------------------------------------

ENSEMBLE_ANSWER: dict[str, object] = {"hourly": {"time": [90 * HOUR, 110 * HOUR], "wind_speed_10m": [5.0, 6.0]}}
CELL_ANSWER: dict[str, object] = {"latitude": 45.0, "longitude": 14.75, "elevation": 82.0, "hourly": {}}


def ensemble_get_json(_url: str, _params: dict[str, str], _timeout: float = 0.0) -> dict[str, object]:
    return ENSEMBLE_ANSWER


def cell_get_json(_url: str, _params: dict[str, str], _timeout: float = 0.0) -> dict[str, object]:
    return CELL_ANSWER


def empty_get_json(_url: str, _params: dict[str, str], _timeout: float = 0.0) -> None:
    return None


def failing_get_json(_url: str, _params: dict[str, str], _timeout: float = 0.0) -> dict[str, object]:
    raise TimeoutError("The read operation timed out")
