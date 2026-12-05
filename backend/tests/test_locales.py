"""The page's language files (frontend/src/locales): all five alike, and a
text for every code the server sends."""

from __future__ import annotations

import json
import re
import unittest

from modelcheck import config
from modelcheck.collect import collector
from modelcheck.engine import catalogue, model_info, variables
from modelcheck.service import intelligence


def _locale(code: str) -> dict[str, object]:
    return json.loads((config.LOCALES_DIR / f"{code}.json").read_text(encoding="utf-8"))


def _shape(node: object, prefix: str = "") -> dict[str, object]:
    """Every key path with its placeholders ({n}, {station}) or list length."""
    if isinstance(node, dict):
        out: dict[str, object] = {}
        for key, value in node.items():  # pyright: ignore[reportUnknownVariableType]
            out |= _shape(value, f"{prefix}.{key}" if prefix else str(key))  # pyright: ignore[reportUnknownArgumentType]
        return out
    if isinstance(node, list):
        return {prefix: len(node)}  # pyright: ignore[reportUnknownArgumentType]
    return {prefix: sorted(re.findall(r"\{(\w+)\}", str(node)))}


def _has(tree: dict[str, object], path: str) -> bool:
    node: object = tree
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]  # pyright: ignore[reportUnknownVariableType]
    return isinstance(node, str) and bool(node.strip())


def _server_codes() -> list[str]:
    """Every locale path the server's codes point to."""
    paths = [f"var.{v.id}.{f}" for v in variables.VARIABLES for f in ("label", "inline", "description")]
    paths += [f"modelKind.{i.kind}" for i in model_info.MODEL_INFO.values()]
    paths += [f"provider.{i.provider}" for i in model_info.MODEL_INFO.values()]
    paths += [f"region.{name}" for name, _box in catalogue.REGIONS] + ["region.Other waters"]
    paths += [f"progress.step.{getattr(collector, n)}" for n in dir(collector) if n.startswith("STEP_")]
    paths += [f"progress.phase.{getattr(collector, n)}.title" for n in dir(collector) if n.startswith("PHASE_")]
    paths += [f"kind.{k}" for k in catalogue.GENERATED_NOTE] + [f"note.kind.{k}" for k in catalogue.GENERATED_NOTE]
    paths += [f"note.station.{c.id}" for c in catalogue.CURATED]
    paths += [f"explain.errors.{code}" for code in intelligence.CHAT_ERROR_STATUS]
    paths += [f"explain.errors.{intelligence.CHAT_FAILED}", "explain.errors.bad_request"]
    return paths


class LocaleTest(unittest.TestCase):
    def test_every_language_has_the_same_keys_and_placeholders(self) -> None:
        english = _shape(_locale("en"))
        for code in config.LANGUAGES:
            with self.subTest(language=code):
                self.assertEqual(_shape(_locale(code)), english)

    def test_every_code_the_server_sends_has_a_text(self) -> None:
        en = _locale("en")
        self.assertEqual([p for p in _server_codes() if not _has(en, p)], [])
