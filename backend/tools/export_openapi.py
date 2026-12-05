#!/usr/bin/env python3
"""Write the API's OpenAPI schema to a file, for the frontend's generated
types (scripts/generate-api-types.sh). Starts nothing and reads no data.

    uv run --project backend python backend/tools/export_openapi.py <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from modelcheck.api.app import create_app


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 1
    # The schema does not depend on the password: the app is built without one.
    schema = create_app(None, run_collector=False).openapi()
    Path(sys.argv[1]).write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
