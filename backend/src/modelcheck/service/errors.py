"""A refused request: an HTTP status and a code the page writes out in its
language (explain.errors.<code> and friends)."""

from __future__ import annotations

from http import HTTPStatus

UNKNOWN_STATION = "unknown_station"
BAD_REQUEST = "bad_request"
NOT_FOUND = "not_found"
# A client asked for more station loads than OPEN_RATE_PER_* allow.
RATE_LIMITED = "rate_limited"


class ServiceError(Exception):
    def __init__(self, status: HTTPStatus, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
