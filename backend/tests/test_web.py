from __future__ import annotations

import http.client
import unittest
import urllib.error

from modelcheck import config
from modelcheck.collect.sources import web


class _Answer:
    """A urlopen answer holding `body` (usable in `with`)."""

    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> _Answer:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


# Failures the fake urlopen raises in turn before answering; the calls it saw.
_URLOPEN_FAILURES: list[Exception] = []
_URLOPEN_CALLS: list[str] = []


def _flaky_urlopen(req: object, timeout: float = 0.0) -> _Answer:
    _URLOPEN_CALLS.append(getattr(req, "full_url", ""))
    if _URLOPEN_FAILURES:
        raise _URLOPEN_FAILURES.pop(0)
    return _Answer(b'{"ok": true}')


class RetryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.saved = (web.urllib.request.urlopen, config.HTTP_RETRY_PAUSE_S)
        web.urllib.request.urlopen = _flaky_urlopen  # pyright: ignore[reportAttributeAccessIssue]
        config.HTTP_RETRY_PAUSE_S = 0.0
        _URLOPEN_CALLS.clear()

    def tearDown(self) -> None:
        web.urllib.request.urlopen, config.HTTP_RETRY_PAUSE_S = self.saved
        _URLOPEN_FAILURES.clear()

    def test_a_transfer_cut_short_is_tried_again(self) -> None:
        # Open-Meteo closing the connection mid-answer (the 62163 backfill).
        _URLOPEN_FAILURES.append(http.client.IncompleteRead(b"x" * 53))
        self.assertEqual(web.get_json("https://example.org/a", {}), {"ok": True})
        self.assertEqual(len(_URLOPEN_CALLS), 2)

    def test_gives_up_after_the_last_try(self) -> None:
        _URLOPEN_FAILURES.extend(ConnectionResetError() for _ in range(config.HTTP_TRIES))
        with self.assertRaises(ConnectionResetError):
            web.get_json("https://example.org/a", {})
        self.assertEqual(len(_URLOPEN_CALLS), config.HTTP_TRIES)

    def test_a_client_error_is_not_retried(self) -> None:
        error = urllib.error.HTTPError("https://example.org/a", 404, "Not Found", None, None)  # type: ignore[arg-type]
        _URLOPEN_FAILURES.append(error)
        with self.assertRaises(urllib.error.HTTPError):
            web.get_json("https://example.org/a", {})
        self.assertEqual(len(_URLOPEN_CALLS), 1)

    def test_the_log_never_shows_the_query(self) -> None:
        url = "https://customer-api.open-meteo.com/v1/forecast?latitude=45&apikey=SECRET"
        self.assertEqual(web.without_query(url), "https://customer-api.open-meteo.com/v1/forecast")
        _URLOPEN_FAILURES.append(ConnectionResetError())
        with self.assertLogs("modelcheck", level="WARNING") as logged:
            web.get_json("https://customer-api.open-meteo.com/v1/forecast", {"apikey": "SECRET"})
        self.assertNotIn("SECRET", "\n".join(logged.output))

    def test_a_missing_file_is_none(self) -> None:
        error = urllib.error.HTTPError("https://example.org/f.nc", 404, "Not Found", None, None)  # type: ignore[arg-type]
        _URLOPEN_FAILURES.append(error)
        self.assertIsNone(web.get_file("https://example.org/f.nc"))
        self.assertEqual(web.get_file("https://example.org/f.nc"), b'{"ok": true}')
