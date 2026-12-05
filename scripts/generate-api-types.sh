#!/usr/bin/env bash
# Regenerate frontend/src/api/schema.ts from the backend's OpenAPI schema.
# Run it whenever backend/src/modelcheck/api/models.py or routes.py change
# (npm run types from the repository root).
#
# openapi-typescript runs through npx in its own environment: it supports
# TypeScript 5 only, the frontend builds with a newer one.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCHEMA_JSON="$(mktemp --suffix=.json)"
trap 'rm -f "$SCHEMA_JSON"' EXIT

uv run --project "$ROOT/backend" python "$ROOT/backend/tools/export_openapi.py" "$SCHEMA_JSON"
npx --yes openapi-typescript@7 "$SCHEMA_JSON" -o "$ROOT/frontend/src/api/schema.ts"
