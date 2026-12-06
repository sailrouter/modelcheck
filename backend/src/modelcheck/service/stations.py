"""Stations: the list for the map and search, one station in full with its
models, where each model is read for it, and tracking when it is opened."""

from __future__ import annotations

import logging
import time
from http import HTTPStatus
from typing import Any

from modelcheck import config
from modelcheck.collect import collector
from modelcheck.collect.sources import open_meteo
from modelcheck.engine import model_info
from modelcheck.engine.catalogue import (
    CURATED,
    STATIONS,
    Model,
    Station,
    marine_models_for,
    measures_marine,
    models_for,
    station,
)
from modelcheck.llm import chat
from modelcheck.service import ratelimit
from modelcheck.service.comparison import available_variables, method_body, variable_defs
from modelcheck.service.errors import RATE_LIMITED, UNKNOWN_STATION, ServiceError
from modelcheck.storage import store

logger = logging.getLogger("modelcheck")
CURATED_IDS = frozenset(c.id for c in CURATED)
# Station loads and grid-cell fetches one client may ask for (config.OPEN_RATE_*).
OPEN_LIMITS = ((config.OPEN_RATE_PER_MINUTE, 60.0), (config.OPEN_RATE_PER_HOUR, 3600.0))


def station_or_error(station_id: str) -> Station:
    """The station with this id, or a refusal (400 unknown_station)."""
    s = station(station_id)
    if s is None:
        raise ServiceError(HTTPStatus.BAD_REQUEST, UNKNOWN_STATION)
    return s


def silent_ids() -> set[str]:
    """Stations currently hidden for sending no measurements."""
    return store.silent_stations(int(time.time()) - config.SILENT_DAYS * 86400)


def stations_body() -> dict[str, Any]:
    """Every station, compact (map and search), plus which are tracked:
    `tracked` lists their ids, most recently viewed first."""
    silent = silent_ids()
    return {
        # Stations found silent (no measurements for a week) are left out.
        "stations": [
            {"id": s.id, "name": s.name, "lat": s.lat, "lon": s.lon, "kind": s.kind,
             "region": s.region, "source": s.source}
            for s in STATIONS if s.id not in silent
        ],
        "tracked": [sid for sid, _seen in store.tracked()],
        "lead_buckets_h": [list(b) for b in config.LEAD_BUCKETS_H],
        "min_obs": config.MIN_OBS_FOR_SCORE,
        "chat_available": chat.available(),
        "variables": variable_defs(),
        "method": method_body(),
    }


def recent_body() -> dict[str, Any]:
    """The RECENT_COUNT stations viewed last, by anyone, most recent first."""
    out: list[dict[str, Any]] = []
    for sid, seen in store.tracked():
        s = station(sid)
        if s is not None:
            out.append({"id": s.id, "name": s.name, "viewed": seen})
        if len(out) == config.RECENT_COUNT:
            break
    return {"stations": out}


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


def model_cells_body(s: Station, client: str = "") -> dict[str, Any]:
    """Where each model is read for the station, with distance and direction
    from it. Missing cells are fetched now (one small request per model)
    and kept, within the client's OPEN_LIMITS (beyond them: the stored cells
    only); a model whose request fails is left out until next time."""
    cells = store.model_cells(s.id)
    missing = [m for m in all_models_for(s) if m.id not in cells]
    if missing and not ratelimit.allow("model_cells", client, OPEN_LIMITS):
        missing = []
    for m in missing:
        try:
            cells[m.id] = open_meteo.fetch_grid_cell(s, m)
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
    marine = marine_models_for(s) if measures_marine(s) else []
    return models_for(s) + marine


def elevation_of(s: Station) -> float | None:
    """Site height above sea level: the catalogue's, else the one read from
    the NDBC station page (Copernicus platforms: at sea, 0 in the catalogue)."""
    if s.elevation_m is not None:
        return s.elevation_m
    return store.station_elevation(s.id)


def track_body(s: Station, client: str = "") -> dict[str, Any]:
    """Mark the station as viewed; queue a load when it is new (its last
    week) or misses data (just the missing stretch). A load counts against
    the client's OPEN_LIMITS (beyond them: 429 rate_limited, nothing marked).
    `loading` tells the page to show the progress card."""
    now = int(time.time())
    if s.id in silent_ids():
        return {"station": s.id, "tracked": False, "loading": False, "silent": True}
    phase = load_phase(s, now)
    if phase is not None and not ratelimit.allow("load", client, OPEN_LIMITS):
        raise ServiceError(HTTPStatus.TOO_MANY_REQUESTS, RATE_LIMITED)
    store.touch_tracked(s.id, now)
    loading = phase is not None and collector.request_load(s.id, phase)
    return {"station": s.id, "tracked": True, "loading": loading, "silent": False}


def load_phase(s: Station, now: int) -> str | None:
    """The load opening the station needs: an activation (not tracked yet),
    a catch-up (data missing), or none."""
    if s.id not in dict(store.tracked()):
        return collector.PHASE_ACTIVATE
    return collector.PHASE_CATCHUP if collector.missing_since(s, now) is not None else None
