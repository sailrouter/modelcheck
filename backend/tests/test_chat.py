from __future__ import annotations

import os

from helpers import HOUR, StoreTestCase

from modelcheck import config
from modelcheck.engine.catalogue import station
from modelcheck.llm import chat
from modelcheck.service.comparison import WIND_VARIABLE
from modelcheck.storage import store


class ChatTest(StoreTestCase):
    def test_series_is_thinned_to_full_hours_and_a_cap(self) -> None:
        obs = [{"t": i * 1800, "wspd": 5.0, "wdir": 60.0, "gust": None} for i in range(800)]
        series = {"observations": obs, "models": {"om_a": [{"t": 0, "wspd": 7.0}]}}
        rows = chat.thin_series(series)
        self.assertLessEqual(len(rows), config.CHAT_SERIES_MAX_POINTS)
        self.assertEqual(rows[0]["om_a"], 7.0)

    def test_brief_holds_the_station_and_its_models(self) -> None:
        s = station("LDRI")
        assert s is not None
        scores = {"since": 0, "until": HOUR, "buckets": []}
        series = {"bucket": [0, 24], "observations": [], "models": {}}
        facts = chat.brief(s, scores, series, WIND_VARIABLE)
        self.assertEqual(facts["station"]["id"], "LDRI")
        self.assertIn("om_aladin_ce", [m["id"] for m in facts["models"]])
        self.assertEqual(facts["quantity"]["unit"], "kn")

    def test_key_is_read_from_the_environment(self) -> None:
        self.assertIsNone(chat.api_key())
        os.environ[config.OPENAI_KEY_ENV] = " sk-env \n"
        try:
            self.assertEqual(chat.api_key(), "sk-env")
        finally:
            os.environ.pop(config.OPENAI_KEY_ENV, None)

    def test_the_reasoning_effort_is_sent_only_when_set(self) -> None:
        saved = config.CHAT_REASONING_EFFORT
        try:
            config.CHAT_REASONING_EFFORT = ""
            self.assertNotIn("reasoning_effort", chat.request_body("sys", [], 100))
            config.CHAT_REASONING_EFFORT = "low"
            body = chat.request_body("sys", [{"role": "user", "content": "q"}], 100)
            self.assertEqual(body["reasoning_effort"], "low")
            self.assertEqual(body["max_completion_tokens"], 100)
            self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        finally:
            config.CHAT_REASONING_EFFORT = saved

    def test_answer_text_reads_the_first_choice(self) -> None:
        answer = {"choices": [{"message": {"role": "assistant", "content": " Bora. "}}]}
        self.assertEqual(chat.answer_text(answer), "Bora.")
        with self.assertRaises(RuntimeError):
            chat.answer_text({"choices": [{"message": {"content": ""}}]})

    def test_the_daily_budget_stops_every_call(self) -> None:
        store.add_llm_usage(chat._today(), config.LLM_DAILY_TOKEN_BUDGET)  # pyright: ignore[reportPrivateUsage]
        with self.assertRaises(RuntimeError) as caught:
            chat.check_budget()
        self.assertEqual(str(caught.exception), "chat_budget_used")

    def test_tokens_are_counted_per_day(self) -> None:
        chat.record_usage({"usage": {"total_tokens": 1234}})
        chat.record_usage({"usage": {"total_tokens": 66}})
        self.assertEqual(store.llm_tokens(chat._today()), 1300)  # pyright: ignore[reportPrivateUsage]
