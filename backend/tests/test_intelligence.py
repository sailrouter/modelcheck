"""SR.Intelligence's guardrails: fixed request text, one call per selection
and hour, rate limits per visitor, refusals with a code."""

from __future__ import annotations

from http import HTTPStatus

from helpers import StoreTestCase

from modelcheck import config
from modelcheck.llm import chat
from modelcheck.service import intelligence, ratelimit
from modelcheck.service.errors import ServiceError

# What the fake model was asked, to check the request.
_ASKED: list[tuple[str, list[dict[str, str]]]] = []
_SELECTION = (7, 1, "wind")


def _fake_complete(system: str, messages: list[dict[str, str]], _max_tokens: int) -> str:
    _ASKED.append((system, messages))
    return "Die Bora kommt hier aus NO."


def _explain(bucket: int = 1, client: str = "198.51.100.7", station: str = "LDRI") -> dict[str, object]:
    return intelligence.explain(station, (7, bucket, "wind"), "de", client)


class GuardrailTest(StoreTestCase):
    def setUp(self) -> None:
        super().setUp()
        ratelimit.reset()
        _ASKED.clear()
        intelligence.explain_cache.clear()
        self._complete = chat._complete  # pyright: ignore[reportPrivateUsage]
        chat._complete = _fake_complete  # pyright: ignore[reportPrivateUsage]

    def tearDown(self) -> None:
        chat._complete = self._complete  # pyright: ignore[reportPrivateUsage]
        ratelimit.reset()

    def test_the_explanation_is_asked_with_the_fixed_request_only(self) -> None:
        self.assertEqual(_explain(), {"explanation": "Die Bora kommt hier aus NO."})
        system, messages = _ASKED[0]
        self.assertIn("PAGE LANGUAGE: German", system)
        self.assertEqual(len(messages), 1)
        self.assertIn("Rijeka airport (Krk) (LDRI)", messages[0]["content"])

    def test_the_same_selection_is_written_once(self) -> None:
        first = _explain()
        again = _explain(client="203.0.113.9")  # any visitor
        self.assertEqual(first, again)
        self.assertEqual(len(_ASKED), 1)  # one model call
        _explain(bucket=2)  # another lead time: a new explanation
        self.assertEqual(len(_ASKED), 2)

    def test_too_many_requests_are_refused(self) -> None:
        for bucket in range(1, config.EXPLAIN_RATE_PER_MINUTE + 1):
            _explain(bucket=bucket)
        over = config.EXPLAIN_RATE_PER_MINUTE + 1
        with self.assertRaises(ServiceError) as caught:
            _explain(bucket=over)
        self.assertEqual((caught.exception.status, caught.exception.code),
                         (HTTPStatus.TOO_MANY_REQUESTS, "chat_rate_limited"))
        _explain(bucket=over, client="203.0.113.9")  # another visitor is not affected

    def test_an_unknown_station_is_refused(self) -> None:
        with self.assertRaises(ServiceError) as caught:
            _explain(station="NOPE")
        self.assertEqual(caught.exception.status, HTTPStatus.BAD_REQUEST)
        self.assertEqual(_ASKED, [])


class WithoutKeyTest(StoreTestCase):
    def test_without_a_key_the_explanation_says_so(self) -> None:
        config.OPENAI_KEY_FILE.unlink(missing_ok=True)
        intelligence.explain_cache.clear()
        with self.assertRaises(ServiceError) as caught:
            intelligence.explain("LDRI", _SELECTION, "en", "198.51.100.1")
        self.assertEqual((caught.exception.status, caught.exception.code),
                         (HTTPStatus.SERVICE_UNAVAILABLE, "chat_unavailable"))
