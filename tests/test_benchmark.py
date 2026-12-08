import unittest
from types import SimpleNamespace
from unittest.mock import patch

from scripts.benchmark import (
    Client,
    bench_context,
    bench_retrieve,
    chat_trial,
    sample_gpu,
    summarize,
)


class ContextFixture:
    def __init__(self, *, size=4096, truncated=False):
        self.size = size
        self.truncated = truncated

    def request(self, route, data=None):
        if route == "/props":
            return {"default_generation_settings": {"n_ctx": self.size}}, 0
        if route == "/v1/models":
            return {"data": [{"id": "qwen4"}]}, 0
        if route == "/tokenize":
            return {"tokens": [1, 2, 3]}, 0
        if route != "/completion":
            raise AssertionError(route)
        cached = len(data["prompt"]) - 1 if data["cache_prompt"] else 0
        return {
            "truncated": self.truncated,
            "content": "cobalt-lantern-4917",
            "timings": {
                "prompt_n": len(data["prompt"]) - cached,
                "cache_n": cached,
                "predicted_n": data["n_predict"],
                "prompt_ms": 100,
                "predicted_per_second": 20,
                "prompt_per_second": 50,
            },
        }, 1


class BenchmarkTests(unittest.TestCase):
    def test_memory_samples_use_the_driver_free_counter(self):
        with (
            patch(
                "scripts.benchmark.subprocess.check_output",
                return_value="22875, 1268\n",
            ) as query,
            sample_gpu() as memory,
        ):
            self.assertEqual(memory["peak_mib"], [22875])
            self.assertEqual(memory["min_free_mib"], [1268])
        self.assertIn("--query-gpu=memory.used,memory.free", query.call_args.args[0])

    def test_retrieval_uses_an_identical_replay_and_requires_token_floor(self):
        requests = []

        def request(route, payload):
            requests.append((route, payload))
            return {
                "model": "fixture",
                "usage": {"prompt_tokens": 50, "completion_tokens": 18},
                "choices": [
                    {
                        "message": {
                            "content": "orchid-vault-2741, cobalt-lantern-4917, ember-dock-8362"
                        }
                    }
                ],
            }, 1.0

        args = SimpleNamespace(
            model="fixture",
            records=4,
            repeat=1,
            min_prompt_tokens=40,
            context=4096,
            generated=64,
            run_label="fixture",
            disable_thinking=True,
        )
        client = SimpleNamespace(request=request)
        first, replay = bench_retrieve(client, args)
        self.assertEqual(requests[0], requests[1])
        self.assertEqual(
            requests[0][1]["chat_template_kwargs"], {"enable_thinking": False}
        )
        self.assertTrue(first["retrieval_passed"])
        self.assertEqual(replay["phase"], "retrieval_replay")
        self.assertIsNone(replay["cached_tokens_reported"])
        args.min_prompt_tokens = 51
        with self.assertRaisesRegex(ValueError, "outside the requested range"):
            list(bench_retrieve(client, args))

    def test_should_account_for_full_prompt_and_reused_prefix(self):
        args = SimpleNamespace(
            context=4096, model="qwen4", generated=64, repeat=1, prompt_tokens=None
        )
        first, replay = bench_context(ContextFixture(), args)
        self.assertEqual(first["prompt_tokens"], 3584)
        self.assertEqual(first["processed_tokens"], 3584)
        self.assertEqual(replay["reused_tokens"], 3583)
        self.assertTrue(replay["needle_found"])
        self.assertIsNone(replay["prefill_tps"])

    def test_should_reject_slot_reduction_and_truncated_results(self):
        args = SimpleNamespace(
            context=4096, model="qwen4", generated=64, repeat=1, prompt_tokens=None
        )
        with self.assertRaisesRegex(ValueError, "Server slot"):
            list(bench_context(ContextFixture(size=2048), args))
        with self.assertRaisesRegex(ValueError, "token accounting"):
            list(bench_context(ContextFixture(truncated=True), args))

    def test_should_keep_wall_time_separate_from_missing_native_timings(self):
        response = {
            "model": "test",
            "usage": {"completion_tokens": 64, "prompt_tokens": 24},
        }
        client = SimpleNamespace(request=lambda route, payload: (response, 2))
        trial = chat_trial(
            client, SimpleNamespace(backend="studio", model="test"), "prompt", 64
        )
        self.assertIsNone(trial["decode_tps"])
        stats = summarize([{"phase": "decode", **trial}])
        self.assertNotIn("decode_tps", stats["decode"])
        self.assertEqual(stats["decode"]["wall_s"]["median"], 2)

    def test_should_restrict_auth_to_local_origin(self):
        for url in (
            "https://example.com",
            "http://127.0.0.1@example.com",
            "http://localhost/api",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                Client(url, "fixture-key", 2)


if __name__ == "__main__":
    unittest.main()
