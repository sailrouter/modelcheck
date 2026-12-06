"""Password protection: HTTP Basic auth against a salted PBKDF2 hash.

The password file holds the username, the salt, the iteration count and
the derived key, never the password. Without the file the service does
not start (see __main__.py), so it can never run unprotected by accident;
only `--dev` (npm run dev, loopback only) runs without it. The check runs
on every request, the page and its files included (api/app.py, basic_auth).

Basic auth sends the password with every request: fine on localhost,
HTTPS-only anywhere else (sailrouter.ai already terminates TLS in nginx).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING

from modelcheck import config

if TYPE_CHECKING:
    from pathlib import Path

# The scheme word an Authorization header starts with (RFC 7617).
BASIC_PREFIX = "Basic "


@dataclass(frozen=True)
class Credentials:
    username: str
    salt: bytes
    iterations: int
    key: bytes


def derive(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def make(username: str, password: str) -> Credentials:
    salt = secrets.token_bytes(config.PBKDF2_SALT_BYTES)
    iterations = config.PBKDF2_ITERATIONS
    return Credentials(username, salt, iterations, derive(password, salt, iterations))


def save(creds: Credentials, path: Path) -> None:
    """Write the file readable by its owner only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {
        "username": creds.username,
        "salt": creds.salt.hex(),
        "iterations": creds.iterations,
        "key": creds.key.hex(),
    }
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, config.SECRET_FILE_MODE)
    with os.fdopen(fd, "w") as f:
        json.dump(body, f, indent=2)
    path.chmod(config.SECRET_FILE_MODE)


def load(path: Path) -> Credentials | None:
    """The stored credentials, or None when the file is missing."""
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    return Credentials(
        username=str(data["username"]),
        salt=bytes.fromhex(data["salt"]),
        iterations=int(data["iterations"]),
        key=bytes.fromhex(data["key"]),
    )


def parse_basic(header: str | None) -> tuple[str, str] | None:
    """(username, password) from an `Authorization: Basic …` header."""
    if not header or not header.startswith(BASIC_PREFIX):
        return None
    try:
        decoded = base64.b64decode(header[len(BASIC_PREFIX):].strip(), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None
    username, sep, password = decoded.partition(":")
    return (username, password) if sep else None


def check(creds: Credentials, header: str | None) -> bool:
    """True when the header carries the right username and password."""
    parsed = parse_basic(header)
    if parsed is None:
        return False
    username, password = parsed
    user_ok = hmac.compare_digest(username.encode("utf-8"), creds.username.encode("utf-8"))
    key_ok = hmac.compare_digest(derive(password, creds.salt, creds.iterations), creds.key)
    return user_ok and key_ok


class Guard:
    """Checks headers, remembering verified ones so PBKDF2 runs once each."""

    def __init__(self, creds: Credentials) -> None:
        self._creds = creds
        self._verified: set[str] = set()

    def allows(self, header: str | None) -> bool:
        if header is None:
            return False
        digest = hashlib.sha256(header.encode("utf-8")).hexdigest()
        if digest in self._verified:
            return True
        if not check(self._creds, header):
            return False
        if len(self._verified) >= config.AUTH_CACHE_MAX:
            self._verified.clear()
        self._verified.add(digest)
        return True
