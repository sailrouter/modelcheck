"""Start the Model check: `python -m modelcheck` (or `npm run dev` from the
repository root, which starts it beside Vite).

Refuses to start without a password (tools/set_password.py), so the
service can never run unprotected by accident. Only `--dev` (used by
`npm run dev`) skips the password, and only on a loopback address.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

import uvicorn

from modelcheck import config
from modelcheck.api import auth
from modelcheck.api.app import create_app

# Loggers whose lines go to the log file and the terminal: ours, and
# uvicorn's request and error lines.
LOGGERS = ("modelcheck", "uvicorn.access", "uvicorn.error")
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def setup_logging() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        config.LOG_FILE, maxBytes=config.LOG_MAX_BYTES, backupCount=config.LOG_BACKUP_COUNT
    )
    terminal = logging.StreamHandler()
    for handler in (file_handler, terminal):
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
    for name in LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers = [file_handler, terminal]
        logger.setLevel(logging.INFO)
        logger.propagate = False


def make_guard(dev: bool) -> auth.Guard | None:
    """The password check; None in development. Exits when that is unsafe."""
    if dev:
        if config.LISTEN_HOST not in config.LOOPBACK_HOSTS:
            sys.exit(f"{config.DEV_FLAG} runs without a password: only on a loopback address, "
                     f"not {config.LISTEN_HOST}.")
        return None
    creds = auth.load(config.AUTH_FILE)
    if creds is None:
        sys.exit(f"No password set. Run tools/set_password.py first ({config.AUTH_FILE}).")
    return auth.Guard(creds)


def main() -> int:
    setup_logging()
    dev = config.DEV_FLAG in sys.argv[1:]
    app = create_app(make_guard(dev))
    suffix = " (development, no password)" if dev else ""
    print(f"Model check on http://{config.LISTEN_HOST}:{config.LISTEN_PORT}{config.URL_PREFIX}/{suffix}")
    uvicorn.run(app, host=config.LISTEN_HOST, port=config.LISTEN_PORT, log_config=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
