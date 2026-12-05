"""SR.Intelligence on the page: a station's description and the explanation
of the local situation, within the rate limits and the explanation cache.

No text from the page reaches the model: the request texts are fixed in
llm/chat.py, and the page only names the selection.
"""

from __future__ import annotations

import logging
import threading
import time
from http import HTTPStatus
from typing import Any

from modelcheck import config
from modelcheck.engine.catalogue import Station, station
from modelcheck.llm import chat
from modelcheck.service import comparison, ratelimit
from modelcheck.service.errors import BAD_REQUEST, ServiceError
from modelcheck.service.stations import elevation_of
from modelcheck.storage import store

logger = logging.getLogger("modelcheck")

EXPLAIN_LIMITS = ((config.EXPLAIN_RATE_PER_MINUTE, 60.0), (config.EXPLAIN_RATE_PER_HOUR, 3600.0))
DESCRIBE_LIMITS = ((config.DESCRIBE_RATE_PER_HOUR, 3600.0),)
CHAT_FAILED = "chat_failed"
CHAT_RATE_LIMITED = "chat_rate_limited"
# Status per chat error code; anything else is a failed call upstream.
CHAT_ERROR_STATUS = {
    "chat_unavailable": HTTPStatus.SERVICE_UNAVAILABLE,
    "chat_budget_used": HTTPStatus.TOO_MANY_REQUESTS,
    CHAT_RATE_LIMITED: HTTPStatus.TOO_MANY_REQUESTS,
}

# Explanations already written: (station, days, bucket, var, lang) ->
# (written at, text), kept for EXPLAIN_CACHE_S.
ExplainKey = tuple[str, int, int, str, str]
explain_cache: dict[ExplainKey, tuple[float, str]] = {}
_explain_lock = threading.Lock()


def language(value: str | None) -> str:
    """A supported language code, else the default (English)."""
    code = str(value or "")
    return code if code in config.LANGUAGES else config.DEFAULT_LANGUAGE


def chat_error(code: str) -> ServiceError:
    """The refusal for a chat error code (logged; the page shows its text)."""
    logger.warning("chat: %s", code)
    return ServiceError(CHAT_ERROR_STATUS.get(code, HTTPStatus.BAD_GATEWAY), code)


def describe(s: Station, lang: str, client: str) -> dict[str, Any]:
    """The station's description in `lang`: the saved one, or written now
    and saved (one request per station and language, within the client's
    rate limit). Which model wrote it stays in the database; the page shows
    only "SR.Intelligence"."""
    saved = store.station_description(s.id, lang)
    if saved:
        return {"description": saved}
    if not ratelimit.allow("describe", client, DESCRIBE_LIMITS):
        raise chat_error(CHAT_RATE_LIMITED)
    try:
        text = chat.describe(s, elevation_of(s), config.LANGUAGES[lang])
    except RuntimeError as exc:
        raise chat_error(str(exc)) from exc
    store.set_station_description(s.id, lang, text, config.CHAT_MODEL)
    return {"description": text}


def _cached(key: ExplainKey) -> str | None:
    now = time.time()
    with _explain_lock:
        for old in [k for k, (at, _t) in explain_cache.items() if now - at > config.EXPLAIN_CACHE_S]:
            del explain_cache[old]
        hit = explain_cache.get(key)
    return hit[1] if hit else None


def explain_key(s: Station, days: int | None, bucket: int | None, var_id: str | None, lang: str) -> ExplainKey:
    """The selection an explanation is written for, with the defaults filled in."""
    n = comparison.clamp(days, config.SCORE_WINDOW_DAYS_DEFAULT, config.SCORE_WINDOW_DAYS_MAX)
    return (s.id, n, comparison.bucket_index(bucket) + 1, comparison.variable_of(var_id).id, lang)


def explain(station_id: str, selection: tuple[int | None, int | None, str | None], lang_code: str | None,
            client: str) -> dict[str, Any]:
    """The local-situation explanation for (days, bucket, var) at a station.
    The same selection within the hour gets the saved text (no new call); a
    new one counts against the client's rate limit."""
    s = station(station_id)
    if s is None:
        raise ServiceError(HTTPStatus.BAD_REQUEST, BAD_REQUEST)
    days, bucket, var_id = selection
    lang = language(lang_code)
    key = explain_key(s, days, bucket, var_id, lang)
    saved = _cached(key)
    if saved is not None:
        return {"explanation": saved}
    if not ratelimit.allow("explain", client, EXPLAIN_LIMITS):
        raise chat_error(CHAT_RATE_LIMITED)
    facts = chat.brief(s, comparison.scores_body(s.id, days, var_id),
                       comparison.series_body(s.id, days, bucket, var_id), comparison.variable_of(var_id))
    try:
        text = chat.explain(s, facts, config.LANGUAGES[lang])
    except RuntimeError as exc:
        raise chat_error(str(exc)) from exc
    with _explain_lock:
        explain_cache[key] = (time.time(), text)
    return {"explanation": text}
