from __future__ import annotations

import unittest

from modelcheck import config
from modelcheck.service import ratelimit

LIMITS = ((2, 60.0),)


class RateLimitTest(unittest.TestCase):
    def setUp(self) -> None:
        ratelimit.reset()

    def test_a_client_is_refused_beyond_the_limit(self) -> None:
        self.assertTrue(ratelimit.allow("x", "a", LIMITS))
        self.assertTrue(ratelimit.allow("x", "a", LIMITS))
        self.assertFalse(ratelimit.allow("x", "a", LIMITS))
        self.assertTrue(ratelimit.allow("x", "b", LIMITS))  # another client
        self.assertTrue(ratelimit.allow("y", "a", LIMITS))  # another kind

    def test_idle_clients_are_dropped_when_the_table_is_full(self) -> None:
        saved = config.RATELIMIT_MAX_CLIENTS
        config.RATELIMIT_MAX_CLIENTS = 3
        try:
            for client in ("a", "b", "c", "d"):
                ratelimit.allow("x", client, LIMITS)
            # Everyone is still inside the window: nothing to drop yet.
            self.assertEqual(len(ratelimit._seen), 4)  # pyright: ignore[reportPrivateUsage]
            ratelimit.allow("x", "e", ((2, 0.0),))  # a zero window: every earlier request has lapsed
            self.assertEqual(list(ratelimit._seen), [("x", "e")])  # pyright: ignore[reportPrivateUsage]
        finally:
            config.RATELIMIT_MAX_CLIENTS = saved
