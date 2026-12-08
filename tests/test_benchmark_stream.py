import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from scripts.benchmark import Client
from scripts.benchmark_stream import stream_trial


class FixtureOpener:
    def __init__(self, events, done=True):
        self.data = b"".join(
            b"data: " + json.dumps(event).encode() + b"\n\n" for event in events
        )
        if done:
            self.data += b"data: [DONE]\n\n"

    def open(self, request, timeout):
        return io.BytesIO(self.data)


class StreamingAccountingTests(unittest.TestCase):
    def client(self, events, done=True):
        client = Client("http://127.0.0.1:8080", "test-only", 1)
        client.opener = FixtureOpener(events, done)
        return client

    def test_role_chunk_is_not_first_output_and_usage_is_retained(self):
        events = [
            {"model": "fixture", "choices": [{"delta": {"role": "assistant"}}]},
            {"choices": [{"delta": {"reasoning_content": "thinking"}}]},
            {"choices": [{"delta": {"content": "answer"}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 4}},
        ]
        result = stream_trial(self.client(events), "fixture", "fixture prompt")
        self.assertEqual(result["output_chunks"], 2)
        self.assertEqual(result["usage"]["completion_tokens"], 4)
        self.assertEqual(result["content"], "answer")
        self.assertGreaterEqual(result["first_content_s"], result["ttft_s"])

    def test_missing_server_accounting_is_rejected(self):
        events = [{"choices": [{"delta": {"content": "answer"}}]}]
        with self.assertRaisesRegex(ValueError, "accounting"):
            stream_trial(self.client(events), "fixture", "prompt")

    def test_incomplete_stream_is_rejected(self):
        events = [
            {
                "choices": [{"delta": {"content": "answer"}}],
                "usage": {"completion_tokens": 3},
            }
        ]
        with self.assertRaisesRegex(ValueError, "complete stream"):
            stream_trial(self.client(events, done=False), "fixture", "prompt")

    def test_wrong_model_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "different model"):
            stream_trial(self.client([{"model": "wrong"}]), "fixture", "prompt")

    def test_public_cli_keeps_workload_summaries_separate(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.headers.get("Authorization") != "Bearer fixture-cli-key":
                    self.send_error(401)
                    return
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append(body)
                events = [
                    {"model": "fixture", "choices": [{"delta": {"content": "hello "}}]},
                    {
                        "model": "fixture",
                        "choices": [
                            {"delta": {"content": "world"}, "finish_reason": "stop"}
                        ],
                    },
                    {
                        "model": "fixture",
                        "choices": [],
                        "usage": {"prompt_tokens": 12, "completion_tokens": 3},
                    },
                ]
                data = (
                    b"".join(
                        b"data: " + json.dumps(event).encode() + b"\n\n"
                        for event in events
                    )
                    + b"data: [DONE]\n\n"
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / "stream.json"
                env = os.environ.copy()
                env["BENCH_API_KEY"] = "fixture-cli-key"
                result = subprocess.run(
                    [
                        sys.executable,
                        "scripts/benchmark.py",
                        "llama",
                        "stream",
                        "--host",
                        f"http://127.0.0.1:{server.server_address[1]}",
                        "--model",
                        "fixture",
                        "--version",
                        "test-fixture",
                        "--settings",
                        "synthetic SSE",
                        "--context",
                        "4096",
                        "--generated",
                        "16",
                        "--repeat",
                        "1",
                        "--output",
                        str(output),
                    ],
                    env=env,
                    cwd=Path(__file__).resolve().parents[1],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(output.read_text())
                self.assertEqual(report["status"], "complete")
                self.assertEqual(
                    set(report["summary"]),
                    {"stream_prose", "stream_code", "stream_reasoning"},
                )
                self.assertEqual(len(requests), 3)
                self.assertTrue(
                    all(
                        not row["chat_template_kwargs"]["enable_thinking"]
                        for row in requests
                    )
                )
                self.assertTrue(
                    all(
                        row["usage"]["completion_tokens"] == 3
                        for row in report["trials"]
                    )
                )
                self.assertNotIn("fixture-cli-key", output.read_text())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
