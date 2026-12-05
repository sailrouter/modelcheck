"""The single-page app under <URL_PREFIX>/: the built files of
config.FRONTEND_DIR, and index.html for every other path, so a reloaded
deep link still opens the app (it reads its selection from the address).

Files under assets/ carry a content hash in their name and are cached for
good; everything else is never cached, so a new build shows at once.
"""

from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from modelcheck import config
from modelcheck.service.errors import NOT_FOUND, ServiceError

FRONTEND_NOT_BUILT = "frontend_not_built"

router = APIRouter(prefix=config.URL_PREFIX, include_in_schema=False)


def resolve(path: str) -> Path | None:
    """The built file `path` names, or None when there is none (or the path
    would lead outside the build folder)."""
    root = config.FRONTEND_DIR.resolve()
    candidate = (root / path).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate


def file_response(file: Path) -> FileResponse:
    asset = file.parent.name == config.SPA_ASSETS_DIR
    cache = config.ASSET_CACHE_CONTROL if asset else config.NO_CACHE_CONTROL
    return FileResponse(file, headers={"Cache-Control": cache})


@router.get("/{path:path}")
def serve(path: str) -> FileResponse:
    """A built file, else index.html. Unknown API paths stay 404."""
    if path == "api" or path.startswith("api/"):
        raise ServiceError(HTTPStatus.NOT_FOUND, NOT_FOUND)
    file = resolve(path) if path else None
    if file is None:
        file = resolve(config.SPA_INDEX)
    if file is None:
        raise ServiceError(HTTPStatus.NOT_FOUND, FRONTEND_NOT_BUILT)
    return file_response(file)
