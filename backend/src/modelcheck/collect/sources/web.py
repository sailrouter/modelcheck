"""The HTTP requests every source shares: JSON and text, tried again when
a transfer breaks off or the server is busy, and Open-Meteo's customer host."""

from __future__ import annotations

import http.client
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from modelcheck import config

logger = logging.getLogger("modelcheck")


def get_json(url: str, params: dict[str, str], timeout: float = config.HTTP_TIMEOUT_S) -> Any:
    """GET `url?params` and decode the JSON answer; None for an empty body
    (aviationweather.gov answers a station without reports with nothing at all).
    A transfer that breaks off or a busy server (is_transient) is tried
    again, up to HTTP_TRIES times in all."""
    full = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(full, headers={"User-Agent": config.HTTP_USER_AGENT})  # noqa: S310 (https URLs from config)
    for attempt in range(1, config.HTTP_TRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                data = resp.read()
            return json.loads(data) if data.strip() else None
        except Exception as exc:
            if attempt == config.HTTP_TRIES or not is_transient(exc):
                raise
            logger.warning("%s: %s, try %d of %d", url, type(exc).__name__, attempt + 1, config.HTTP_TRIES)
            time.sleep(config.HTTP_RETRY_PAUSE_S * attempt)
    raise AssertionError("unreachable")  # the loop returns or raises


def is_transient(exc: Exception) -> bool:
    """A failure worth trying again: the connection dropped or the answer was
    cut short, or the server said it is busy (HTTP_RETRY_STATUSES). A timeout
    is not retried: the long Previous Runs requests would wait minutes."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in config.HTTP_RETRY_STATUSES
    return isinstance(exc, (http.client.IncompleteRead, http.client.RemoteDisconnected, ConnectionResetError))


def om_get(url: str, params: dict[str, str], timeout: float = config.HTTP_TIMEOUT_S) -> Any:
    """GET an Open-Meteo endpoint; with a subscription key the request goes
    to its customer host (`customer-<host>`) with the key attached."""
    key = config.OPEN_METEO_API_KEY
    if not key:
        return get_json(url, params, timeout)
    customer = url.replace("https://", "https://customer-", 1)
    return get_json(customer, params | {"apikey": key}, timeout)


def get_text(url: str) -> str:
    """GET a text resource (NDBC's data files and station pages)."""
    req = urllib.request.Request(url, headers={"User-Agent": config.HTTP_USER_AGENT})  # noqa: S310 (https URLs from config)
    with urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT_S) as resp:  # noqa: S310
        return resp.read().decode("utf-8", errors="replace")
