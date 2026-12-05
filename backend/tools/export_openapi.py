#!/usr/bin/env python3
"""Write the API's OpenAPI schema to a file, for the frontend's generated
types (scripts/generate-api-types.sh). Starts nothing and reads no data.

    uv run --project backend python backend/tools/export_openapi.py <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from modelcheck.api import auth
from modelcheck.api.app import create_app

# The schema does not depend on the password; a throw-away one builds the app.
_SCHEMA_ONLY_USER = "schema"
_SCHEMA_ONLY_PASSWORD = "schema-export-only"  # noqa: S105 (never stored, never a real login)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 1
    guard = auth.Guard(auth.make(_SCHEMA_ONLY_USER, _SCHEMA_ONLY_PASSWORD))
    schema = create_app(guard, run_collector=False).openapi()
    Path(sys.argv[1]).write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
