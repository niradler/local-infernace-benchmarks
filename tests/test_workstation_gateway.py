import hashlib
import json
import tempfile
import threading
import unittest
from contextlib import contextmanager
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from scripts import fetch_qwen4
from scripts.benchmark import Client
from scripts.workstation_gateway import Gateway
from scripts.workstation_models import Cache, load_registry, select_profile, tune

PAYLOAD = b"disposable checkpoint fixture"
KEY = "fixture-local-key-0123456789"


@contextmanager
def running(server):
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def reply(self, data, content_type="application/json", status=200, **headers):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/weights.gguf":
            start, end = map(int, self.headers["Range"].split("=")[1].split("-"))
            self.server.downloads += 1
            self.reply(
                PAYLOAD[start : end + 1],
                "application/octet-stream",
                206,
                **{"Content-Range": f"bytes {start}-{end}/{len(PAYLOAD)}"},
            )
        elif self.path == "/props":
            self.reply(b'{"default_generation_settings":{"n_ctx":4096}}')
        elif self.path == "/v1/models":
            self.reply(b'{"data":[{"id":"fixture"}]}')
        else:
            self.reply(b"{}", status=404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/chat/completions":
            response = {
                "model": body["model"],
                "choices": [{"message": {"content": "fixture response"}}],
            }
            if body.get("stream"):
                self.reply(
                    b'data: {"choices":[{"delta":{"content":"fixture response"}}]}\n\ndata: [DONE]\n\n',
                    "text/event-stream",
                )
                return
        elif self.path == "/tokenize":
            response = {"tokens": [1, 2, 3]}
        else:
            count = len(body["prompt"])
            reused = count - 1 if body["cache_prompt"] else 0
            response = {
                "truncated": False,
                "content": "cobalt-lantern-4917",
                "timings": {
                    "cache_n": reused,
                    "prompt_n": count - reused,
                    "predicted_n": body["n_predict"],
                    "prompt_per_second": 100,
                    "predicted_per_second": 20,
                    "prompt_ms": 200,
                },
            }
        self.reply(json.dumps(response).encode())


class FixtureRuntime:
    def __init__(self, origin):
        self.origin = origin
        self.active = None
        self.starts = []

    def host_id(self):
        return "fixture-host"

    def start(self, model, checkpoint, profile, *, stopping=None):
        if checkpoint.read_bytes() != PAYLOAD:
            raise ValueError("Fixture checkpoint is incomplete")
        self.starts.append(profile)
        self.active = model.storage_id
        return Client(self.origin, "", 4)

    def stop(self):
        self.active = None


def create_registry(directory):
    path = directory / "registry.json"
    profile = {
        "kv": "q4_0",
        "batch": 512,
        "ubatch": 256,
        "cpu_expert_layers": 4,
        "lazy_engram": True,
    }
    path.write_text(
        json.dumps(
            {
                "fixture": {
                    "repo": "fixture/model",
                    "revision": "abc0123",
                    "entrypoint": "weights.gguf",
                    "files": {
                        "weights.gguf": {
                            "size": len(PAYLOAD),
                            "sha256": hashlib.sha256(PAYLOAD).hexdigest(),
                        }
                    },
                    "context": 4096,
                    "profiles": {
                        "balanced": profile,
                        "fast": dict(profile, cpu_expert_layers=0),
                    },
                    "default_profile": "balanced",
                },
            }
        )
    )
    return load_registry(path)


class WorkstationLifecycleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.models = create_registry(self.root)
        self.model = self.models["fixture"]
        self.fixture = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        self.fixture.downloads = 0
        self.origin = self.enterContext(running(self.fixture))
        local_download = patch(
            "scripts.workstation_models.download", side_effect=self.download
        )
        self.enterContext(local_download)

    def download(self, root, remote, workers, **options):
        options["base"] = self.origin
        fetch_qwen4.download(root, remote, workers, **options)

    def request(self, address, *, token=KEY, model="fixture", stream=False):
        request = Request(
            address + "/v1/chat/completions",
            data=json.dumps(
                {"model": model, "stream": stream, "messages": []}
            ).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=10) as reply:
            return reply.read()

    def test_first_inference_downloads_then_eviction_restores_the_same_model(self):
        runtime = FixtureRuntime(self.origin)
        with Cache(self.root / "cache", 1).exclusive() as cache:
            gateway = Gateway(0, self.models, cache, runtime, KEY)
            with running(gateway) as address:
                for token, model, status in [
                    ("bad", "fixture", 401),
                    (KEY, "unlisted/hub-model", 404),
                ]:
                    with self.assertRaises(HTTPError) as failure:
                        self.request(address, token=token, model=model)
                    self.assertEqual(failure.exception.code, status)
                    failure.exception.close()
                self.assertEqual(self.fixture.downloads, 0)
                self.assertIn(b"data: [DONE]", self.request(address, stream=True))
                self.assertIn(b"fixture response", self.request(address))
                self.assertEqual(self.fixture.downloads, 1)
                with gateway.active_lock:
                    gateway.cache.touch(self.model, now=1)
                    now = 91 * 86400
                    self.assertEqual(
                        cache.prune(
                            self.models, active=runtime.active, apply=True, now=now
                        ),
                        [],
                    )
                    runtime.stop()
                    preview = cache.prune(self.models, now=now)
                    self.assertEqual(
                        preview,
                        [{"model": "fixture", "bytes": len(PAYLOAD), "evicted": False}],
                    )
                    self.assertTrue(
                        cache.path(self.model, self.model.entrypoint).is_file()
                    )
                    self.assertTrue(
                        cache.prune(self.models, apply=True, now=now)[0]["evicted"]
                    )
                    self.assertFalse(
                        cache.path(self.model, self.model.entrypoint).exists()
                    )
                self.assertIn(b"fixture response", self.request(address))
                self.assertEqual(self.fixture.downloads, 2)

    def test_empirical_tuning_persists_winner_for_only_the_measured_host(self):
        path = self.root / "cache"
        with Cache(path, 1).exclusive() as cache:
            runtime = FixtureRuntime(self.origin)
            with (
                patch("scripts.workstation_models.sample_gpu", self.sample_gpu),
                patch(
                    "scripts.workstation_models.statistics.median",
                    side_effect=[1.1, 0.9],
                ),
            ):
                report = tune(cache, runtime, self.model, repeats=2, max_vram_mib=300)
            self.assertEqual(report["winner"], "fast")
            self.assertEqual(runtime.starts, ["balanced", "fast"])
        with Cache(path, 1).exclusive() as cache:
            self.assertEqual(
                select_profile(cache, self.model, runtime.host_id()), "fast"
            )
            self.assertEqual(
                select_profile(cache, self.model, "other-machine"), "balanced"
            )

    @contextmanager
    def sample_gpu(self):
        yield {"peak_mib": [250]}

    def test_cache_refuses_unmanaged_directory_and_a_second_owner(self):
        external = self.root / "external"
        external.mkdir()
        (external / "other.gguf").write_bytes(b"keep this file")
        with self.assertRaisesRegex(ValueError, "dedicated"):
            Cache(external, 1)
        path = self.root / "cache"
        with (
            Cache(path, 1).exclusive(),
            self.assertRaisesRegex(ValueError, "in use"),
            Cache(path, 1).exclusive(),
        ):
            self.fail("Concurrent owner acquired cache lock")

    def test_automatic_maintenance_unloads_idle_then_evicts_and_respects_pin(self):
        with Cache(self.root / "cache", 1).exclusive() as cache:
            checkpoint = cache.ensure(self.model)
            cache.touch(self.model, now=1)
            pinned = replace(self.model, pinned=True)
            self.assertEqual(cache.prune({"fixture": pinned}, apply=True), [])
            runtime = FixtureRuntime(self.origin)
            runtime.active = self.model.storage_id
            with Gateway(
                0, self.models, cache, runtime, KEY, evict=True, idle_seconds=1
            ) as gateway:
                gateway.last_activity -= 2
                gateway.service_actions()
            self.assertIsNone(runtime.active)
            self.assertFalse(checkpoint.exists())
