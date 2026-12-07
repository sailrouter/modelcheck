"""SR.Intelligence: the local-situation explanation and the station descriptions.

There is no free chat. On request the page asks for one thing, an
explanation of the local situation at the open station; the request text
is fixed here, so no user text ever reaches the model. The model gets a
brief of exactly what the page shows (station, period, every lead bucket's
scores, a thinned time series, the models with their grid spacing), never
raw database rows and never anything newer than the page itself shows.
The background a good answer needs (bora jets, double penalty, airport
stations, smoothing) lives in the system prompt; the numbers live in the
brief. Answers are advisory and in the page's language.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from datetime import UTC, datetime
from typing import Any

from modelcheck import config
from modelcheck.engine.catalogue import Station, models_for
from modelcheck.engine.variables import WIND, Variable
from modelcheck.storage import store

logger = logging.getLogger("modelcheck")

SYSTEM_PROMPT = """\
You are SR.Intelligence, SailRouter's assistant on the Model check page. You \
explain the local situation at the station shown on a page that compares \
weather models with what is \
measured at one station by the sea, anywhere in the world, for sailors. The \
station's sea area, kind and distance from the sea are in DATA. DATA.quantity \
says what is compared right now: the wind (10-minute mean), gusts, air \
pressure, air or dew-point temperature, wave height, mean wave period, wave \
direction or water temperature, with its unit. The page ranks models by how \
close their saved forecasts came to the measured value, per lead time \
(forecast made 0-24 h ahead, 24-48 h, ...).

Ground every number in DATA below. If DATA does not hold something, say so; \
never invent measurements or scores. A cell with status "not_enough_data" \
has too few hours to judge. `km_from_sea` is the station's distance from the \
sea: 0 means it stands in the water (a buoy or platform) or right on the \
shore, more means inland. Place the station from its position, sea area \
and kind in DATA; do not name a sea or region that does not follow from \
them. Take the prevailing direction from the measured directions in DATA, \
not from general knowledge; where the two differ, say so. Bias is forecast minus measured: positive means \
the model forecast too much (too much wind, too high waves, too warm). For \
the wind, `bias_kn` and `mae_kn` are in knots; for the other quantities \
`bias` and `mae` are in DATA.quantity.unit. For a direction (the wind's \
`dir_mae_deg` and `dir_bias_deg`, or wave direction's `mae` and `bias`) the \
error is the mean smallest angle between forecast and measured, and the \
bias is the mean turn from measured to forecast in degrees: positive means \
the forecast direction lies clockwise of the measured one (veered, to the \
right when you face the wind or the waves), negative counter-clockwise \
(backed, to the left).

Waves are measured only at buoys and platforms (NDBC, and Copernicus Marine \
for source "copernicus") and compared with wave models (ECMWF WAM, MFWAM, \
GFS-Wave, DWD GWAM/EWAM). The measured period is an average or mean period, \
compared with the models' mean wave period. Water temperature is \
compared with one ocean model only, so there is no real ranking there. \
Airport pressure is QNH where no sea-level pressure is reported; at a low \
coastal airport the two are close.

Background you should use when it explains a result:
- Airport stations stand near, not on, the sea. Over open water and in \
channels the wind is often stronger than at the airport.
- Bora (NE wind off the Velebit and the hills behind Rijeka and Senj) blows \
in jets a few kilometres wide with calmer wakes between them. A point a few \
kilometres off can read 10 kn instead of 30 kn.
- Double penalty: a fine-grid model (about 2 km) that places a real jet or \
wake slightly wrong is punished twice in a point comparison. A coarse model \
(10-25 km) smooths jets away and can win the ranking by being right for the \
wrong reason.
- WeatherNext 3 is shown as the mean of a 64-member ensemble, which smooths \
peaks.
- The 0-24 h column partly measures how well a model starts from the current \
weather; columns from 1 day on are the fairer forecast comparison.
- Regional models are weakest near the edge of their area (HARMONIE's areas \
end at 44 N, built for the North Sea and Baltic).
- Open-Meteo reads each model at a nearby land grid cell of similar height. On \
a coarse grid that cell can lie well away from the station (at Rijeka, ECMWF \
IFS is read at 45.0 N 14.75 E, over the Kvarner).
- Measured gusts, where reported, are often closer to what fine models show \
in bora than the mean wind is.
- Station kinds: "airport" (METAR, 10 m mast), "buoy" (moored at sea: the \
truest open-water measurement), "fixed" (pier, lighthouse, harbour or coastal \
mast), "oilrig" (offshore platform, often 30-60 m up), "moored" (a buoy or \
offshore platform from Copernicus Marine, the European ocean service; some \
measure waves only). Wind measured at any \
height other than 10 m is brought to 10 m with a log profile (a buoy at 4 m \
about +9 %, a platform at 50 m about -15 %); that is an estimate in itself.
- Caribbean: the trade wind (mostly E to NE, stronger in winter, the \
"Christmas winds") dominates; squalls under passing showers give short gusts \
no model places exactly. Island airports sit in the lee or on the windward \
side of their island, which changes the measured wind. Besides the global \
models only Canada's GEM RDPS (10 km) reaches the Caribbean, near the \
southern edge of its area; no high-resolution model covers it.
- The high-resolution regional models here cover parts of Europe and, with \
Canada's GEM HRDPS (2.5 km, 48 h ahead only), Canada and the northern USA; \
GEM RDPS (10 km, 84 h) covers North America. Elsewhere only the global \
models are compared (DATA lists the models).

You may use general knowledge of the station's surroundings (coastline, \
islands, channels, mountains) and of the local winds (bora, jugo/sirocco, \
maestral, the thermal sea breeze, their seasons). Keep it apart from DATA: \
say what is typical for the place and what the numbers here show.

Style: write in the language named in PAGE LANGUAGE. Keep model names, \
station names and units as they are. Plain text, bold only for the key \
points. No headings, no lists. Write for sailors, not for programmers:
- Never write DATA's field names, codes or raw values (such as km_from_sea, \
mae_kn, dir_bias_deg, not_enough_data, 0.0 km). Say it in words: "at sea", \
"2 km inland", "direction error", "too few hours to judge".
- Give position as a place (east of the Lesser Antilles, at the mouth of \
the Kvarner), not as coordinates.
- Use few numbers: at most three or four per paragraph, rounded as the page \
shows them (1.1 kn, 7°). Never list every lead time. Name the best model, \
the one furthest off, and how the ranking changes from the short to the \
long lead times.

Order, one short paragraph each, four or five in all:
1. Where the station is and what surrounds it.
2. The typical local winds and when they blow, and how they make this \
station differ from the open water nearby.
3. What the measurements in DATA show for this period.
4. Which models do best and worst here, and how that changes with lead time.
5. Why, from the background above, if it explains the result; then one \
sentence that this is not a navigation forecast and that safety decisions \
need official forecasts and warnings.
"""

# The one request the page can make (fixed here; the page sends no text).
EXPLAIN_REQUEST = """\
Explain the local situation at {station} for the quantity in \
DATA.quantity, in the order and style the system prompt sets: the \
surroundings, the typical local winds and their effect on this station, \
what the measurements show, which models handle this place well or badly \
and how that changes with lead time, and why."""


DESCRIBE_PROMPT = """\
You write a short description of where a weather station stands, for \
sailors comparing weather models with its measurements. STATION gives its \
name, code, kind (airport, buoy, fixed coastal station, oilrig, moored buoy or \
platform), position, \
distance from the sea, height above sea level, country code and operator.

Write two or three plain sentences in the language named in LANGUAGE: where it is (island, bay, \
headland, harbour, open sea; the nearest town or coast if you know it), what \
surrounds it (water, flat land, hills or mountains close by), and which \
winds it is open to or sheltered from, if that follows from the place. Use \
only what STATION says and well-known geography; if you are not sure about \
the surroundings, stay general rather than guess. No headings, no lists, no \
numbers that are not in STATION.
"""


def api_key() -> str | None:
    """The OpenAI key from the environment (.env), None when it is unset."""
    return os.environ.get(config.OPENAI_KEY_ENV, "").strip() or None


def available() -> bool:
    return api_key() is not None


def _iso(t: int) -> str:
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M UTC")


def thin_series(series: dict[str, Any]) -> list[dict[str, Any]]:
    """Observation times with every model's forecast, at most
    CHAT_SERIES_MAX_POINTS rows, evenly spaced."""
    by_model = {
        mid: {p["t"]: p["wspd"] for p in pts} for mid, pts in series["models"].items()
    }
    rows = [
        {"utc": _iso(o["t"]), "measured_kn": o["wspd"], "gust_kn": o["gust"],
         "dir_deg": o["wdir"]}
        | {mid: vals[o["t"]] for mid, vals in by_model.items() if o["t"] in vals}
        for o in series["observations"]
        if o["t"] % 3600 == 0
    ]
    return _thin(rows)


def _thin(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    step = max(1, -(-len(rows) // config.CHAT_SERIES_MAX_POINTS))
    return rows[::step]


def thin_value_series(series: dict[str, Any]) -> list[dict[str, Any]]:
    """Like thin_series, for one quantity other than the wind."""
    by_model = {mid: {p["t"]: p["v"] for p in pts} for mid, pts in series["models"].items()}
    rows = [
        {"utc": _iso(o["t"]), "measured": o["v"]}
        | {mid: vals[o["t"]] for mid, vals in by_model.items() if o["t"] in vals}
        for o in series["observations"]
        if o["t"] % 3600 == 0
    ]
    return _thin(rows)


def brief(
    s: Station, scores: dict[str, Any], series: dict[str, Any], v: Variable
) -> dict[str, Any]:
    """Everything the model may use to answer, as one JSON-ready dict."""
    thinned = thin_series(series) if v.id == WIND else thin_value_series(series)
    return {
        "station": {"id": s.id, "name": s.name, "lat": s.lat, "lon": s.lon, "note": s.note,
                    "region": s.region, "kind": s.kind, "source": s.source,
                    "km_from_sea": s.coast_km,
                    "anemometer_height_m": store.station_heights().get(s.id, s.height_m)},
        "quantity": {"id": v.id, "name": v.label, "unit": v.unit, "kind": v.kind},
        "period": {"from": _iso(scores["since"]), "to": _iso(scores["until"])},
        "models": [
            {"id": m.id, "label": m.label, "grid_km": m.resolution_km,
             "regional_area": m.domain}
            for m in models_for(s, v.id)
        ],
        "scores_by_lead": scores["buckets"],
        "selected_lead_h": series["bucket"],
        "series_selected_lead": thinned,
    }


def explain(s: Station, facts: dict[str, Any], page_language: str) -> str:
    """The local-situation explanation for the station, from the page's
    facts, in `page_language` (English, German, ...).

    Raises RuntimeError when no key is set, the budget is used or the API
    call fails."""
    system = (f"{SYSTEM_PROMPT}\nPAGE LANGUAGE: {page_language}\n"
              f"DATA:\n{json.dumps(facts, ensure_ascii=False)}")
    request = EXPLAIN_REQUEST.format(station=f"{s.name} ({s.id})")
    return _complete(system, [{"role": "user", "content": request}], config.CHAT_MAX_TOKENS)


def station_facts(s: Station, elevation_m: float | None) -> dict[str, Any]:
    """What the description may be built on: catalogue facts only."""
    return {
        "name": s.name, "code": s.id, "kind": s.kind, "lat": s.lat, "lon": s.lon,
        "km_from_sea": s.coast_km, "elevation_m": elevation_m,
        "country_code": s.country or None, "operator": s.operator or None,
        "sea_area": s.region, "note": s.note,
    }


def describe(s: Station, elevation_m: float | None, language_name: str) -> str:
    """A short description of where the station is, in `language_name`
    (English, German, ...); raises like explain()."""
    facts = json.dumps(station_facts(s, elevation_m), ensure_ascii=False)
    content = f"Describe this station.\nLANGUAGE: {language_name}\nSTATION:\n{facts}"
    return _complete(DESCRIBE_PROMPT, [{"role": "user", "content": content}],
                     config.DESCRIBE_MAX_TOKENS)


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def check_budget() -> None:
    """Refuse once today's tokens (UTC) reach the daily budget."""
    if store.llm_tokens(_today()) >= config.LLM_DAILY_TOKEN_BUDGET:
        raise RuntimeError("chat_budget_used")


def record_usage(answer: dict[str, Any]) -> None:
    """Count the call's tokens (prompt, reasoning and reply) for today."""
    usage = answer.get("usage")
    store.add_llm_usage(_today(), usage_of(usage if isinstance(usage, dict) else {}))


def count(value: object) -> int:
    return value if isinstance(value, int) else 0


def usage_of(usage: dict[str, Any]) -> store.LlmUsage:
    """OpenAI's usage, split by price: input it had not cached, cached input
    (the fixed system prompt, a tenth of the price), output with the reasoning."""
    details = usage.get("prompt_tokens_details")
    cached = count(details.get("cached_tokens")) if isinstance(details, dict) else 0
    prompt = count(usage.get("prompt_tokens"))
    return store.LlmUsage(count(usage.get("total_tokens")), max(prompt - cached, 0), cached,
                          count(usage.get("completion_tokens")))


def request_body(system: str, messages: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    """The Chat Completions request; the reasoning effort only when one is set."""
    body: dict[str, Any] = {
        "model": config.CHAT_MODEL,
        # `max_completion_tokens`, not `max_tokens`: gpt-5+ refuses the latter.
        "max_completion_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, *messages],
    }
    if config.CHAT_REASONING_EFFORT:
        body["reasoning_effort"] = config.CHAT_REASONING_EFFORT
    return body


def _complete(system: str, messages: list[dict[str, str]], max_tokens: int) -> str:
    """One Chat Completions call within the daily budget; the reply text,
    or RuntimeError."""
    key = api_key()
    if key is None:
        raise RuntimeError("chat_unavailable")
    check_budget()
    req = urllib.request.Request(  # noqa: S310 (URL from config, set by the operator)
        config.CHAT_URL,
        data=json.dumps(request_body(system, messages, max_tokens)).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=config.CHAT_TIMEOUT_S) as resp:  # noqa: S310
            answer = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning("OpenAI call failed: %s", failure_reason(exc))
        raise RuntimeError("chat_failed") from exc
    record_usage(answer)
    return answer_text(answer)


def failure_reason(exc: Exception) -> str:
    """Why a call failed, for the log: the HTTP status with OpenAI's error
    code and message, or the network error. Never the key."""
    if not isinstance(exc, urllib.error.HTTPError):
        return f"{type(exc).__name__}: {exc}"
    try:
        error = json.loads(exc.read()).get("error") or {}
    except (OSError, ValueError, AttributeError):
        error = {}
    return f"HTTP {exc.code} {error.get('code') or error.get('type') or ''} {error.get('message') or ''}".strip()


def answer_text(answer: dict[str, Any]) -> str:
    """The reply text from a Chat Completions answer, or raise chat_failed."""
    choices = answer.get("choices") or []
    message = choices[0].get("message", {}) if choices else {}
    text = message.get("content") if isinstance(message, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("chat_failed")
    return text.strip()
