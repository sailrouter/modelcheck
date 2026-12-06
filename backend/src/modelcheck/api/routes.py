"""The JSON API under <URL_PREFIX>/api. Each route translates HTTP to one
service function and back; nothing is decided here.

  GET  /stations                       every station (compact) and which are tracked
  GET  /station?station=&lang=         one station in full, with its models
  GET  /describe?station=&lang=        a short description of where it stands
                                       (written once by SR.Intelligence, then saved)
  GET  /model_cells?station=           where each model is read for the station
  GET  /status                         what the collector is loading right now
  GET  /recent                         the stations viewed last, by anyone
  POST /track {station}                mark it viewed; a new one is tracked and
                                       its last week loaded at once
  GET  /scores?station=&days=&var=     ranked scores per lead-time bucket
  GET  /series?station=&days=&bucket=&var=  measured values and each model's
                                       forecast for the same hours
  POST /explain {station, days, bucket, var, lang}  SR.Intelligence explains the
                                       local situation (the request text is fixed)
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Depends, Request

from modelcheck import config
from modelcheck.api.models import (
    Description,
    ErrorBody,
    ExplainRequest,
    Explanation,
    ModelCells,
    Recent,
    Scores,
    Series,
    StationDetail,
    StationList,
    Status,
    Track,
    TrackRequest,
)
from modelcheck.collect import progress
from modelcheck.service import comparison, intelligence, stations
from modelcheck.service.errors import BAD_REQUEST, ServiceError

# Every refusal answers {"error": <code>} (api/app.py turns ServiceError into it).
_ERRORS: dict[int | str, dict[str, Any]] = {
    HTTPStatus.BAD_REQUEST.value: {"model": ErrorBody},
}
_LIMITED_ERRORS: dict[int | str, dict[str, Any]] = _ERRORS | {
    HTTPStatus.TOO_MANY_REQUESTS.value: {"model": ErrorBody},
}
_CHAT_ERRORS: dict[int | str, dict[str, Any]] = _ERRORS | {
    status.value: {"model": ErrorBody}
    for status in (HTTPStatus.TOO_MANY_REQUESTS, HTTPStatus.BAD_GATEWAY, HTTPStatus.SERVICE_UNAVAILABLE)
}

router = APIRouter(prefix=f"{config.URL_PREFIX}/api")


def client_of(request: Request) -> str:
    """Who is asking, for the rate limits: the address nginx forwards
    (X-Real-IP, trusted only from this machine), else the peer address."""
    peer = request.client.host if request.client else ""
    forwarded = request.headers.get(config.FORWARDED_IP_HEADER, "").strip()
    return forwarded if forwarded and peer in config.TRUSTED_PROXIES else peer


def limit_body(request: Request) -> None:
    """Refuse a request body larger than MAX_BODY_BYTES before reading it,
    and a body of unstated length (chunked), which could be any size."""
    if "transfer-encoding" in request.headers:
        raise ServiceError(HTTPStatus.BAD_REQUEST, BAD_REQUEST)
    try:
        length = int(request.headers.get("content-length", "0"))
    except ValueError:
        length = config.MAX_BODY_BYTES + 1
    if length > config.MAX_BODY_BYTES:
        raise ServiceError(HTTPStatus.BAD_REQUEST, BAD_REQUEST)


@router.get("/stations", response_model=StationList)
def get_stations() -> dict[str, Any]:
    return stations.stations_body()


@router.get("/station", response_model=StationDetail, responses=_ERRORS)
def get_station(station: str, lang: str | None = None) -> dict[str, Any]:
    return stations.station_body(stations.station_or_error(station), intelligence.language(lang))


@router.get("/describe", response_model=Description, responses=_CHAT_ERRORS)
def get_description(request: Request, station: str, lang: str | None = None) -> dict[str, Any]:
    s = stations.station_or_error(station)
    return intelligence.describe(s, intelligence.language(lang), client_of(request))


@router.get("/model_cells", response_model=ModelCells, responses=_ERRORS)
def get_model_cells(request: Request, station: str) -> dict[str, Any]:
    return stations.model_cells_body(stations.station_or_error(station), client_of(request))


@router.get("/status", response_model=Status)
def get_status() -> dict[str, Any]:
    return progress.snapshot()


@router.get("/recent", response_model=Recent)
def get_recent() -> dict[str, Any]:
    return stations.recent_body()


@router.post("/track", response_model=Track, responses=_LIMITED_ERRORS, dependencies=[Depends(limit_body)])
def post_track(request: Request, body: TrackRequest) -> dict[str, Any]:
    return stations.track_body(stations.station_or_error(body.station), client_of(request))


@router.get("/scores", response_model=Scores, response_model_exclude_none=True, responses=_ERRORS)
def get_scores(station: str, days: int | None = None, var: str | None = None) -> dict[str, Any]:
    s = stations.station_or_error(station)
    return comparison.scores_body(s.id, days, var)


@router.get("/series", response_model=Series, response_model_exclude_none=True, responses=_ERRORS)
def get_series(station: str, days: int | None = None, bucket: int | None = None,
               var: str | None = None) -> dict[str, Any]:
    s = stations.station_or_error(station)
    return comparison.series_body(s.id, days, bucket, var)


@router.post("/explain", response_model=Explanation, responses=_CHAT_ERRORS,
             dependencies=[Depends(limit_body)])
def post_explain(request: Request, body: ExplainRequest) -> dict[str, Any]:
    selection = (body.days, body.bucket, body.var)
    return intelligence.explain(body.station, selection, body.lang, client_of(request))
