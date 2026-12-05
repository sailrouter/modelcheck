"""Test setup, run before any test module is imported: a throw-away data
folder (never the real var/) and no OpenAI key from the environment."""

from __future__ import annotations

import os
import tempfile

os.environ["MODELCHECK_DATA_DIR"] = tempfile.mkdtemp(prefix="modelcheck-test-")
os.environ.pop("OPENAI_API_KEY", None)
