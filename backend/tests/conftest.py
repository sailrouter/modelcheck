"""Test setup, run before any test module is imported: a throw-away data
folder (never the real var/), no .env file and no OpenAI key."""

from __future__ import annotations

import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="modelcheck-test-")
os.environ["MODELCHECK_DATA_DIR"] = _TEST_DIR
os.environ["MODELCHECK_ENV_FILE"] = os.path.join(_TEST_DIR, "no.env")
os.environ.pop("OPENAI_API_KEY", None)
