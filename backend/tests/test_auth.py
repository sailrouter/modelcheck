from __future__ import annotations

import unittest

from helpers import basic

from modelcheck import config
from modelcheck.api import auth


class AuthTest(unittest.TestCase):
    def setUp(self) -> None:
        self.creds = auth.make("skipper", "correct horse")

    def test_right_and_wrong_passwords(self) -> None:
        self.assertTrue(auth.check(self.creds, basic("skipper", "correct horse")))
        self.assertFalse(auth.check(self.creds, basic("skipper", "wrong")))
        self.assertFalse(auth.check(self.creds, basic("crew", "correct horse")))
        self.assertFalse(auth.check(self.creds, None))
        self.assertFalse(auth.check(self.creds, "Basic not-base64!"))

    def test_file_round_trip_is_private(self) -> None:
        path = config.DATA_DIR / "auth-test.json"
        auth.save(self.creds, path)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("correct horse", path.read_text())
        loaded = auth.load(path)
        assert loaded is not None
        self.assertTrue(auth.check(loaded, basic("skipper", "correct horse")))

    def test_guard_remembers_a_verified_header(self) -> None:
        guard = auth.Guard(self.creds)
        header = basic("skipper", "correct horse")
        self.assertTrue(guard.allows(header))
        self.assertTrue(guard.allows(header))
        self.assertFalse(guard.allows(basic("skipper", "nope")))
