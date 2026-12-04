import threading
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from embedding_priority import Scheduler
from llm_gateway.priority import prioritize


class PriorityTests(unittest.TestCase):
    def test_query_bypasses_background_delay_and_model_is_serial(self):
        scheduler = Scheduler(interval=10)
        token = scheduler.lease("acquire")
        background_entered = threading.Event()
        def background():
            with scheduler.slot():
                background_entered.set()
        worker = threading.Thread(target=background)
        worker.start()
        try:
            with scheduler.slot(query=True):
                self.assertFalse(background_entered.is_set())
                scheduler.lease("release", token)
                self.assertFalse(background_entered.wait(0.05))
            self.assertTrue(background_entered.wait(1))
        finally:
            scheduler.lease("release", token)
            worker.join(timeout=1)
        self.assertFalse(worker.is_alive())

    def test_overlapping_chats_release_and_expire_independently(self):
        scheduler = Scheduler(ttl=30)
        with patch("embedding_priority.time.monotonic", return_value=100):
            first = scheduler.lease("acquire")
            second = scheduler.lease("acquire")
        with patch("embedding_priority.time.monotonic", return_value=120):
            scheduler.lease("renew", second)
            scheduler.lease("release", first)
            self.assertTrue(scheduler.active())
        with patch("embedding_priority.time.monotonic", return_value=151):
            self.assertFalse(scheduler.active())
        with scheduler.slot() as throttled:
            self.assertFalse(throttled)

    def test_stream_cancellation_releases_priority(self):
        events = []
        @contextmanager
        def scope(enabled):
            events.append("acquire")
            try:
                yield
            finally:
                events.append("release")
        class Gateway:
            provider_name = "ollama"
            api_url = "http://127.0.0.1:11434/v1/chat/completions"
            @prioritize(stream=True)
            def stream(self):
                yield "first"
                yield "second"
        with patch("llm_gateway.priority.chat_priority", scope), patch("llm_gateway.priority.provider_allowed", return_value=True):
            stream = Gateway().stream()
            self.assertEqual(next(stream), "first")
            stream.close()
        self.assertEqual(events, ["acquire", "release"])

    def test_generation_exception_releases_priority(self):
        events = []
        @contextmanager
        def scope(enabled):
            try:
                yield
            finally:
                events.append("release")
        class Gateway:
            provider_name = "ollama"
            api_url = "http://127.0.0.1:11434/v1/chat/completions"
            @prioritize()
            def generate(self):
                raise RuntimeError("test")
        with patch("llm_gateway.priority.chat_priority", scope), patch("llm_gateway.priority.provider_allowed", return_value=True):
            with self.assertRaises(RuntimeError):
                Gateway().generate()
        self.assertEqual(events, ["release"])


if __name__ == "__main__":
    unittest.main()
