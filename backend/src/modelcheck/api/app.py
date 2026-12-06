"""The FastAPI application: password check on every request, the JSON API,
the single-page app, and the collector running beside them."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException

from modelcheck import config
from modelcheck.api import routes, spa
from modelcheck.api.auth import Guard
from modelcheck.collect import collector
from modelcheck.service.errors import BAD_REQUEST, NOT_FOUND, ServiceError
from modelcheck.storage import store

TITLE = "Model check"


def create_app(guard: Guard | None, run_collector: bool = True) -> FastAPI:
    """The application, protected by `guard` (None: open, for development
    and the schema export). Tests leave the collector off."""
    app = FastAPI(title=TITLE, lifespan=_with_collector if run_collector else _without_collector,
                  docs_url=None, redoc_url=None, openapi_url=f"{config.URL_PREFIX}/api/openapi.json")
    app.state.guard = guard
    app.middleware("http")(basic_auth)
    app.add_exception_handler(ServiceError, service_error)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(RequestValidationError, validation_error)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(HTTPException, http_error)  # pyright: ignore[reportArgumentType]
    app.add_api_route("/", to_page, include_in_schema=False)
    app.add_api_route(config.URL_PREFIX, to_page, include_in_schema=False)
    app.include_router(routes.router)
    app.include_router(spa.router)
    return app


@asynccontextmanager
async def _with_collector(_app: FastAPI) -> AsyncIterator[None]:
    store.init_db()
    stop = collector.start()
    try:
        yield
    finally:
        stop.set()


@asynccontextmanager
async def _without_collector(_app: FastAPI) -> AsyncIterator[None]:
    store.init_db()
    yield


async def basic_auth(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """Every request, the page and its files included, needs the password
    (unless the app runs without a guard). Every answer carries the
    security headers."""
    guard: Guard | None = request.app.state.guard
    if guard is not None and not guard.allows(request.headers.get("authorization")):
        refused = Response(status_code=HTTPStatus.UNAUTHORIZED,
                           headers={"WWW-Authenticate": f'Basic realm="{config.AUTH_REALM}", charset="UTF-8"'})
        refused.headers.update(config.SECURITY_HEADERS)
        return refused
    response = await call_next(request)
    if request.url.path.startswith(f"{config.URL_PREFIX}/api/"):
        response.headers["Cache-Control"] = config.NO_CACHE_CONTROL
    response.headers.update(config.SECURITY_HEADERS)
    return response


def to_page() -> RedirectResponse:
    """The bare prefix and the server root both lead to the page."""
    return RedirectResponse(f"{config.URL_PREFIX}/", status_code=HTTPStatus.MOVED_PERMANENTLY)


def service_error(_request: Request, exc: ServiceError) -> JSONResponse:
    return JSONResponse({"error": exc.code}, status_code=exc.status)


def validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    """A malformed request (wrong types, missing station): 400 bad_request."""
    return JSONResponse({"error": BAD_REQUEST}, status_code=HTTPStatus.BAD_REQUEST)


def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    code = NOT_FOUND if exc.status_code == HTTPStatus.NOT_FOUND else str(exc.detail)
    return JSONResponse({"error": code}, status_code=exc.status_code)
