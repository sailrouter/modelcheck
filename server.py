#!/usr/bin/env python3
"""Model check: how close each weather model came to a real station.

Tiny stdlib HTTP server (no external dependencies). It serves one page
and its JSON, all behind a password, and runs the collection loop
(collector.py) in a background thread.

    python3 set_password.py   # once
    python3 server.py         # then open the address it prints

Routes (under config.URL_PREFIX, default /modelcheck):

  GET /                          the page
  GET /app.js, /science.js, /share.js   its scripts
  GET /favicon.svg               its icon
  GET /locales/<lang>.json       the page texts (en, de, fr, it, es)
  GET /vendor/leaflet/*          the map library (Leaflet 1.9.4, vendored)
  GET /api/stations              every station (compact) and which are tracked
  GET /api/station?station=&lang=   one station in full, with its models
  GET /api/describe?station=&lang=  a short description of where it stands
                                 (written once by the chat model, then saved)
  GET /api/model_cells?station=  where each model is read for the station
                                 (its grid cell; fetched once, then saved)
  GET /api/status                what the collector is loading right now
  POST /api/track                {station}: mark it viewed; a new one is
                                 tracked and its last week loaded at once
  GET /api/scores?station=&days=&var=  ranked scores per lead-time bucket
                                 for one quantity (variables.py; default wind)
  GET /api/series?station=&days=&bucket=&var=  the measured values and each
                                 model's forecast for the same hours
  POST /api/explain              {station, days, bucket, var, lang}: SR.Intelligence
                                 explains the local situation from the page's facts
                                 (the request text is fixed; there is no free chat)

Only times at least config.PUBLIC_DELAY_S in the past are ever returned:
Google's real-time terms cover WeatherNext 3 data newer than one hour.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from typing import Any

import auth
import chat
import collector
import config
import model_info
import progress
import ratelimit
import scoring
import sources
import store
from catalogue import (
    CURATED, REGIONS, SOURCE_NDBC, STATIONS, Model, Station, marine_models_for, model, models_for,
    station,
)
from variables import GUST, VARIABLES, WIND, Variable, variable

logger = logging.getLogger("modelcheck")
_WIND = next(v for v in VARIABLES if v.id == WIND)
CURATED_IDS = frozenset(c.id for c in CURATED)

# Route -> (file under static/, content type). A whitelist: nothing else in
# static/ is served. Leaflet 1.9.4 is vendored (checked against its
# published SRI hashes) so the page does not depend on a CDN.
_STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
           "/app.js": ("app.js", "text/javascript; charset=utf-8"),
           "/science.js": ("science.js", "text/javascript; charset=utf-8"),
           "/share.js": ("share.js", "text/javascript; charset=utf-8"),
           "/favicon.svg": ("favicon.svg", "image/svg+xml"),
           "/logo.svg": ("logo.svg", "image/svg+xml"),
           "/vendor/leaflet/leaflet.js": ("vendor/leaflet/leaflet.js", "text/javascript; charset=utf-8"),
           "/vendor/leaflet/leaflet.css": ("vendor/leaflet/leaflet.css", "text/css; charset=utf-8")}
# The page texts, one file per language.
_STATIC |= {f"/locales/{code}.json": (f"locales/{code}.json", "application/json; charset=utf-8")
            for code in config.LANGUAGES}


def _int_param(query: dict[str, list[str]], name: str, default: int, top: int) -> int:
    try:
        value = int(query.get(name, [str(default)])[0])
    except ValueError:
        return default
    return max(1, min(value, top))


def _window(query: dict[str, list[str]]) -> tuple[int, int]:
    """(since, until) for the requested number of days, ending one public
    delay before now."""
    days = _int_param(
        query, "days", config.SCORE_WINDOW_DAYS_DEFAULT, config.SCORE_WINDOW_DAYS_MAX
    )
    until = int(time.time()) - config.PUBLIC_DELAY_S
    return until - days * 86400, until


def language(value: object) -> str:
    """A supported language code, else the default (English)."""
    code = str(value or "")
    return code if code in config.LANGUAGES else config.DEFAULT_LANGUAGE


def stations_body() -> dict[str, Any]:
    """Every station, compact (map and search), plus which are tracked:
    `tracked` lists their ids, most recently viewed first."""
    silent = silent_ids()
    return {
        # Stations found silent (no measurements for a week) are left out.
        "stations": [
            {"id": s.id, "name": s.name, "lat": s.lat, "lon": s.lon, "kind": s.kind,
             "region": s.region}
            for s in STATIONS if s.id not in silent
        ],
        "tracked": [sid for sid, _seen in store.tracked()],
        "regions": [name for name, _box in REGIONS],
        "lead_buckets_h": [list(b) for b in config.LEAD_BUCKETS_H],
        "min_obs": config.MIN_OBS_FOR_SCORE,
        "chat_available": chat.available(),
        "variables": variable_defs(),
        "method": method_body(),
    }


def method_body() -> dict[str, Any]:
    """The numbers behind the comparison, for the page's method box (taken
    from the settings, so the text always matches what is computed)."""
    return {
        "tolerance_min": config.OBS_MATCH_TOLERANCE_S // 60,
        "roughness_m": config.SEA_ROUGHNESS_M,
        "target_height_m": config.TARGET_HEIGHT_M,
        "delay_h": config.PUBLIC_DELAY_S // 3600,
        "direction_min_kn": config.DIRECTION_MIN_KN,
        "min_hours": config.MIN_OBS_FOR_SCORE,
        "obs_interval_min": config.OBS_INTERVAL_S // 60,
        "forecast_interval_h": config.FORECAST_INTERVAL_S // 3600,
        "ci_percent": 95,
    }


def silent_ids() -> set[str]:
    """Stations currently hidden for sending no measurements."""
    return store.silent_stations(int(time.time()) - config.SILENT_DAYS * 86400)


def station_body(s: Station, lang: str = config.DEFAULT_LANGUAGE) -> dict[str, Any]:
    """One station in full: note, measuring height, models compared there,
    and its description in `lang` if one is saved."""
    tracked = dict(store.tracked())
    since = store.first_observation(s.id)
    return {
        "id": s.id, "name": s.name, "lat": s.lat, "lon": s.lon, "note": s.note,
        # Curated notes are translated in the locale files (note.station.<id>);
        # generated ones the page builds from kind, distance and operator.
        "curated": s.id in CURATED_IDS,
        "region": s.region, "source": s.source, "kind": s.kind, "coast_km": s.coast_km,
        "elevation_m": elevation_of(s), "country": s.country, "operator": s.operator,
        "description": store.station_description(s.id, lang),
        "height_m": collector.height_of(s), "map_half_span_deg": s.map_half_span_deg,
        "tracked": s.id in tracked, "last_viewed": tracked.get(s.id),
        "silent": s.id in silent_ids(),
        "record_since": since,
        "short_record": since is not None and since > time.time() - config.SHORT_RECORD_S,
        "variables": available_variables(s),
        # Every model compared here, for any quantity (colours, legend, tooltips).
        "models": [model_body(m) for m in all_models_for(s)],
    }


def model_body(m: Model) -> dict[str, Any]:
    """A model with what its tooltip shows: who runs it and what kind it is
    (codes the page writes out in its language), grid spacing, horizon and
    area (domain None = the whole world)."""
    info = model_info.info_for(m.id)
    return {
        "id": m.id, "label": m.label, "group": m.group,
        "provider": info.provider if info else "", "kind": info.kind if info else "",
        "resolution_km": m.resolution_km, "max_lead_h": m.max_lead_h,
        "domain": list(m.domain) if m.domain else None,
    }


def model_cells_body(s: Station) -> dict[str, Any]:
    """Where each model is read for the station, with distance and direction
    from it. Missing cells are fetched now (one small request per model)
    and kept; a model whose request fails is left out until next time."""
    cells = store.model_cells(s.id)
    for m in all_models_for(s):
        if m.id in cells:
            continue
        try:
            cells[m.id] = sources.fetch_grid_cell(s, m)
        except Exception:
            logger.exception("grid cell %s %s could not be read", s.id, m.id)
            continue
        store.set_model_cell(s.id, m.id, cells[m.id])
    return {"station": s.id, "cells": {mid: _cell_body(s, cell) for mid, cell in cells.items()}}


def _cell_body(s: Station, cell: tuple[float, float, float | None]) -> dict[str, Any]:
    lat, lon, elevation = cell
    return {"lat": lat, "lon": lon, "elevation_m": elevation,
            "km": round(model_info.distance_km(s.lat, s.lon, lat, lon), 1),
            "compass": model_info.compass(s.lat, s.lon, lat, lon)}


def all_models_for(s: Station) -> list[Model]:
    """The atmospheric models, plus the marine ones where waves are measured."""
    marine = marine_models_for(s) if s.source == SOURCE_NDBC else []
    return models_for(s) + marine


def elevation_of(s: Station) -> float | None:
    """Site height above sea level: the catalogue's, else the one read from
    the NDBC station page."""
    if s.elevation_m is not None:
        return s.elevation_m
    return store.station_elevation(s.id)


def describe_body(s: Station, lang: str, client: str) -> tuple[HTTPStatus, dict[str, Any]]:
    """The station's description in `lang`: the saved one, or written now
    and saved (one request per station and language, within the client's
    rate limit). Which model wrote it stays in the database; the page shows
    only "SR.Intelligence"."""
    saved = store.station_description(s.id, lang)
    if saved:
        return HTTPStatus.OK, {"description": saved}
    if not ratelimit.allow("describe", client, _DESCRIBE_LIMITS):
        return _chat_error("chat_rate_limited")
    try:
        text = chat.describe(s, elevation_of(s), config.LANGUAGES[lang])
    except RuntimeError as exc:
        return _chat_error(str(exc))
    store.set_station_description(s.id, lang, text, config.CHAT_MODEL)
    return HTTPStatus.OK, {"description": text}


def track_body(s: Station) -> dict[str, Any]:
    """Mark the station as viewed; queue a load when it is new (its last
    week) or misses data (just the missing stretch). `loading` tells the
    page to show the progress card."""
    now = int(time.time())
    if s.id in silent_ids():
        return {"station": s.id, "tracked": False, "loading": False, "silent": True}
    if store.touch_tracked(s.id, now):
        loading = collector.request_load(s.id, collector.PHASE_ACTIVATE)
    elif collector.missing_since(s, now) is not None:
        loading = collector.request_load(s.id, collector.PHASE_CATCHUP)
    else:
        loading = False
    return {"station": s.id, "tracked": True, "loading": loading}


_EXPLAIN_LIMITS = ((config.EXPLAIN_RATE_PER_MINUTE, 60.0), (config.EXPLAIN_RATE_PER_HOUR, 3600.0))
_DESCRIBE_LIMITS = ((config.DESCRIBE_RATE_PER_HOUR, 3600.0),)


# Explanations already written: (station, days, bucket, var, lang) ->
# (written at, text), kept for EXPLAIN_CACHE_S.
_explain_cache: dict[tuple[str, int, int, str, str], tuple[float, str]] = {}
_explain_lock = threading.Lock()


def _explain_key(s: Station, query: dict[str, list[str]], lang: str) -> tuple[str, int, int, str, str]:
    days = _int_param(query, "days", config.SCORE_WINDOW_DAYS_DEFAULT, config.SCORE_WINDOW_DAYS_MAX)
    bucket = _int_param(query, "bucket", 1, len(config.LEAD_BUCKETS_H))
    return (s.id, days, bucket, _variable(query).id, lang)


def _cached_explanation(key: tuple[str, int, int, str, str]) -> str | None:
    now = time.time()
    with _explain_lock:
        for old in [k for k, (at, _t) in _explain_cache.items() if now - at > config.EXPLAIN_CACHE_S]:
            del _explain_cache[old]
        hit = _explain_cache.get(key)
    return hit[1] if hit else None


def explain_body(body: dict[str, Any], client: str) -> tuple[HTTPStatus, dict[str, Any]]:
    """The local-situation explanation: {station, days, bucket, var, lang}.
    No text from the page reaches the model. The same request within the
    hour gets the saved text (no new call); a new one counts against the
    client's rate limit."""
    s = station(str(body.get("station", "")))
    if s is None:
        return HTTPStatus.BAD_REQUEST, {"error": "bad_request"}
    query = {"days": [str(body.get("days", ""))], "bucket": [str(body.get("bucket", ""))],
             "var": [str(body.get("var", WIND))]}
    lang = language(body.get("lang"))
    key = _explain_key(s, query, lang)
    saved = _cached_explanation(key)
    if saved is not None:
        return HTTPStatus.OK, {"explanation": saved}
    if not ratelimit.allow("explain", client, _EXPLAIN_LIMITS):
        return _chat_error("chat_rate_limited")
    facts = chat.brief(s, scores_body(s.id, query), series_body(s.id, query), _variable(query))
    try:
        text = chat.explain(s, facts, config.LANGUAGES[lang])
    except RuntimeError as exc:
        return _chat_error(str(exc))
    with _explain_lock:
        _explain_cache[key] = (time.time(), text)
    return HTTPStatus.OK, {"explanation": text}


# Status per chat error code; anything else is a failed call upstream.
_CHAT_ERROR_STATUS = {
    "chat_unavailable": HTTPStatus.SERVICE_UNAVAILABLE,
    "chat_budget_used": HTTPStatus.TOO_MANY_REQUESTS,
    "chat_rate_limited": HTTPStatus.TOO_MANY_REQUESTS,
}


def _chat_error(code: str) -> tuple[HTTPStatus, dict[str, Any]]:
    logger.warning("chat: %s", code)
    return _CHAT_ERROR_STATUS.get(code, HTTPStatus.BAD_GATEWAY), {"error": code}


def _variable(query: dict[str, list[str]]) -> Variable:
    """The quantity asked for (`var`); wind when missing or unknown."""
    return variable(query.get("var", [WIND])[0]) or _WIND


def variable_defs() -> list[dict[str, Any]]:
    """What the page needs to show each quantity."""
    return [
        {"id": v.id, "label": v.label, "unit": v.unit, "kind": v.kind,
         "decimals": v.decimals, "from_zero": v.from_zero}
        for v in VARIABLES
    ]


def available_variables(s: Station) -> list[str]:
    """The quantities this station can be compared on: wind always, gusts
    once it has reported one, others once measured and forecast here."""
    measured = store.measured_variables(s.id)
    if store.has_gusts(s.id):
        measured.add(GUST)
    return [v.id for v in VARIABLES
            if v.id == WIND or (v.id in measured and models_for(s, v.id))]


def _measured(station_id: str, v: Variable, since: int, until: int) -> dict[int, Any]:
    """The measurements by full hour, from the longest lead time before the
    window on: the persistence baseline of the skill score."""
    start = since - int(config.LEAD_BUCKETS_H[-1][1] * 3600)
    if v.id in (WIND, GUST):
        obs = store.observations(station_id, start, until)
        if v.id == WIND:
            return {scoring.hour_of(o.obs_time): o for o in obs}
        return {scoring.hour_of(o.obs_time): o.gust for o in obs if o.gust is not None}
    return {scoring.hour_of(o.obs_time): o.value for o in store.obs_values(station_id, v.id, start, until)}


def _scored(station_id: str, v: Variable, since: int, until: int) -> list[dict[str, Any]]:
    s = station(station_id)
    model_ids = [m.id for m in models_for(s, v.id)] if s else []
    measured = _measured(station_id, v, since, until)
    if v.id == WIND:
        return scoring.score(store.pairs(station_id, since, until), model_ids, measured)
    if v.id == GUST:
        pairs = scoring.gust_pairs(store.pairs(station_id, since, until))
    else:
        pairs = store.value_pairs(station_id, v.id, since, until)
    return scoring.score_values(pairs, model_ids, v.kind, measured)


def scores_body(station_id: str, query: dict[str, list[str]]) -> dict[str, Any]:
    since, until = _window(query)
    v = _variable(query)
    buckets = _scored(station_id, v, since, until)
    for b in buckets:
        for row in b["models"]:
            m = model(row["model"])
            row["label"] = m.label if m else row["model"]
    return {"station": station_id, "var": v.id, "since": since, "until": until,
            "buckets": buckets}


def series_body(station_id: str, query: dict[str, list[str]]) -> dict[str, Any]:
    since, until = _window(query)
    v = _variable(query)
    index = _int_param(query, "bucket", 1, len(config.LEAD_BUCKETS_H)) - 1
    lead_min, lead_max = config.LEAD_BUCKETS_H[index]
    head = {"station": station_id, "var": v.id, "since": since, "until": until,
            "bucket": [lead_min, lead_max]}
    window = (since, until, lead_min, lead_max)
    if v.id == WIND:
        return head | _wind_series(station_id, window)
    points, rows = _value_points(station_id, v, window)
    return head | {"observations": points,
                   "models": scoring.value_series(rows, v.kind, v.decimals)}


def _wind_series(station_id: str, window: tuple[int, int, float, float]) -> dict[str, Any]:
    since, until, lead_min, lead_max = window
    obs = store.observations(station_id, since, until)
    forecasts = store.forecasts_in_bucket(station_id, since, until, lead_min, lead_max)
    return {
        "observations": [
            {"t": o.obs_time, "wspd": o.wspd, "wdir": o.wdir, "gust": o.gust} for o in obs
        ],
        "models": scoring.model_series(forecasts),
    }


def _value_points(
    station_id: str, v: Variable, window: tuple[int, int, float, float]
) -> tuple[list[dict[str, Any]], list[tuple[str, int, float]]]:
    """Measured points and (model, valid, value) forecast rows of one quantity."""
    since, until, lead_min, lead_max = window
    if v.id == GUST:
        obs = store.observations(station_id, since, until)
        forecasts = store.forecasts_in_bucket(station_id, since, until, lead_min, lead_max)
        points = [{"t": o.obs_time, "v": o.gust} for o in obs if o.gust is not None]
        return points, scoring.gust_forecasts(forecasts)
    measured = store.obs_values(station_id, v.id, since, until)
    forecast = store.fc_values_in_bucket(station_id, v.id, since, until, lead_min, lead_max)
    return ([{"t": o.obs_time, "v": o.value} for o in measured],
            [(f.model, f.valid, f.value) for f in forecast])


class Handler(BaseHTTPRequestHandler):
    server_version = "modelcheck"
    guard: auth.Guard  # set in main()

    def do_GET(self) -> None:  # noqa: N802 (stdlib name)
        if not self.guard.allows(self.headers.get("Authorization")):
            self._unauthorised()
            return
        url = urllib.parse.urlsplit(self.path)
        # The bare prefix and the server root both lead to the page.
        if url.path in (config.URL_PREFIX, "/"):
            self._redirect(config.URL_PREFIX + "/")
            return
        if not url.path.startswith(config.URL_PREFIX + "/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        route = url.path[len(config.URL_PREFIX):]
        query = urllib.parse.parse_qs(url.query)
        if route in _STATIC:
            self._send_static(*_STATIC[route])
        else:
            self._api(route, query)

    def do_POST(self) -> None:  # noqa: N802 (stdlib name)
        if not self.guard.allows(self.headers.get("Authorization")):
            self._unauthorised()
            return
        route = urllib.parse.urlsplit(self.path).path[len(config.URL_PREFIX):]
        if route not in ("/api/explain", "/api/track"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        body = self._read_json()
        if body is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "bad_request"})
        elif route == "/api/explain":
            self._send_json(*explain_body(body, self._client()))
        else:
            s = station(str(body.get("station", "")))
            if s is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "unknown_station"})
            else:
                self._send_json(HTTPStatus.OK, track_body(s))

    def _client(self) -> str:
        """Who is asking, for the rate limits: the address nginx forwards
        (X-Real-IP, trusted only from this machine), else the peer address."""
        peer = self.client_address[0]
        forwarded = self.headers.get(config.FORWARDED_IP_HEADER, "").strip()
        return forwarded if forwarded and peer in config.TRUSTED_PROXIES else peer

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > config.MAX_BODY_BYTES:
            return None
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError:
            return None
        return body if isinstance(body, dict) else None

    def _api(self, route: str, query: dict[str, list[str]]) -> None:
        if route == "/api/stations":
            self._send_json(HTTPStatus.OK, stations_body())
            return
        if route == "/api/status":
            self._send_json(HTTPStatus.OK, progress.snapshot())
            return
        station_id = query.get("station", [""])[0]
        s = station(station_id)
        if s is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "unknown_station"})
        elif route == "/api/station":
            self._send_json(HTTPStatus.OK, station_body(s, language(query.get("lang", [""])[0])))
        elif route == "/api/describe":
            self._send_json(*describe_body(s, language(query.get("lang", [""])[0]), self._client()))
        elif route == "/api/model_cells":
            self._send_json(HTTPStatus.OK, model_cells_body(s))
        elif route == "/api/scores":
            self._send_json(HTTPStatus.OK, scores_body(station_id, query))
        elif route == "/api/series":
            self._send_json(HTTPStatus.OK, series_body(station_id, query))
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def _unauthorised(self) -> None:
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", f'Basic realm="{config.AUTH_REALM}", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _redirect(self, location: str) -> None:
        self.send_response(HTTPStatus.MOVED_PERMANENTLY)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send_static(self, name: str, content_type: str) -> None:
        self._send(HTTPStatus.OK, (config.STATIC_DIR / name).read_bytes(), content_type)

    def _send_json(self, status: HTTPStatus, body: dict[str, Any]) -> None:
        self._send(status, json.dumps(body).encode("utf-8"), "application/json")

    def _send(self, status: HTTPStatus, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        logger.info("%s %s", self.address_string(), format % args)


def _setup_logging() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        config.LOG_FILE, maxBytes=config.LOG_MAX_BYTES, backupCount=config.LOG_BACKUP_COUNT
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.addHandler(logging.StreamHandler())
    logger.setLevel(logging.INFO)


def main() -> int:
    _setup_logging()
    creds = auth.load(config.AUTH_FILE)
    if creds is None:
        print(f"No password set. Run set_password.py first ({config.AUTH_FILE}).", file=sys.stderr)
        return 1
    Handler.guard = auth.Guard(creds)
    store.init_db()
    stop = collector.start()
    httpd = ThreadingHTTPServer((config.LISTEN_HOST, config.LISTEN_PORT), Handler)
    print(f"Model check on http://{config.LISTEN_HOST}:{config.LISTEN_PORT}{config.URL_PREFIX}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
