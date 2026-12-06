#!/usr/bin/env python3
"""Set the Model check's username and password.

    uv run --project backend python backend/tools/set_password.py
    (or npm run set-password from the repository root)

Asks for both on the terminal (the password is not echoed and never
appears on a command line) and writes only a salted PBKDF2 hash to
data/auth.json. Run it again to change them; restart the server after.
"""

from __future__ import annotations

import getpass
import sys

from modelcheck import config
from modelcheck.api import auth


def main() -> int:
    username = input("Username: ").strip()
    if not username or ":" in username:
        print("A username is required and may not contain ':'.", file=sys.stderr)
        return 1
    password = getpass.getpass("Password: ")
    if len(password) < config.PASSWORD_MIN_CHARS:
        print(f"Use at least {config.PASSWORD_MIN_CHARS} characters.", file=sys.stderr)
        return 1
    if getpass.getpass("Repeat password: ") != password:
        print("The passwords differ.", file=sys.stderr)
        return 1
    auth.save(auth.make(username, password), config.AUTH_FILE)
    print(f"Saved to {config.AUTH_FILE}. Restart the server to use it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
