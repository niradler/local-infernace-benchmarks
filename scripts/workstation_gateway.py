"""Opt-in, loopback-only OpenAI API for the workstation's managed model cache."""

import argparse
import hmac
import json
import logging
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request

from scripts.workstation_models import (
    Cache,
    Runtime,
    SeppiaRuntime,
    bounded,
    load_registry,
    plain_path,
    select_profile,
    tune,
)

LOG = logging.getLogger("workstation_gateway")
MAX_BODY = 8 * 1024**2
ROUTES = {"/v1/chat/completions": "chat", "/v1/embeddings": "embed"}


class Gateway(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        port,
        models,
        cache,
        runtime,
        api_key,
        *,
        evict=False,
        retention_days=90,
        idle_seconds=600,
    ):
        self.models = models
        self.cache = cache
        self.runtime = runtime
        self.host_id = runtime.host_id()
        self.authorization = f"Bearer {api_key}".encode()
        self.active_lock = threading.Lock()
        self.closing = threading.Event()
        self.evict = evict
        self.retention_days = retention_days
        self.idle_seconds = idle_seconds
        self.last_activity = time.monotonic()
        self.next_maintenance = time.monotonic()
        super().__init__(("127.0.0.1", port), Handler)

    def service_actions(self):
        now = time.monotonic()
        if now < self.next_maintenance or not self.active_lock.acquire(blocking=False):
            return
        self.next_maintenance = now + 60
        try:
            if self.runtime.active and now - self.last_activity >= self.idle_seconds:
                self.runtime.stop()
            if self.evict:
                for result in self.cache.prune(
                    self.models,
                    retention_days=self.retention_days,
                    active=self.runtime.active,
                    apply=True,
                ):
                    LOG.info("Evicted %s (%s bytes)", result["model"], result["bytes"])
        except (OSError, ValueError) as error:
            LOG.error("Cache maintenance failed (%s)", type(error).__name__)
        finally:
            self.active_lock.release()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)
        self.response_started = False

    def log_message(self, *_args):
        # Request targets and bodies never go into the operator's log.
        return

    def respond(self, status, payload, *, retry_after=None):
        body = json.dumps(payload).encode()
        self.response_started = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        self.end_headers()
        self.wfile.write(body)

    def fail(self, status, message, *, retry_after=None):
        self.respond(status, {"error": {"message": message}}, retry_after=retry_after)

    def authenticated(self):
        values = self.headers.get_all("Authorization", [])
        if len(values) != 1 or not hmac.compare_digest(
            values[0].encode(), self.server.authorization
        ):
            self.fail(401, "A valid workstation bearer key is required")
            return False
        return True

    def do_GET(self):
        if not self.authenticated():
            return
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
        elif self.path == "/v1/models":
            models = [
                {
                    "id": alias,
                    "object": "model",
                    "created": 0,
                    "owned_by": "local",
                    "context_length": model.context,
                }
                for alias, model in self.server.models.items()
            ]
            self.respond(200, {"object": "list", "data": models})
        else:
            self.fail(404, "Unknown endpoint")

    def read_body(self):
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) != 1:
            raise ValueError("A single Content-Length is required")
        length = int(lengths[0])
        if not 1 <= length <= MAX_BODY:
            raise ValueError("Request body exceeds the supported range")
        return self.rfile.read(length)

    def relay(self, client, payload):
        request = Request(
            client.host + self.path,
            data=json.dumps(payload).encode(),
            headers=client.headers,
        )
        try:
            upstream = client.opener.open(request, timeout=client.timeout)
        except HTTPError as error:
            error.close()
            self.fail(
                400 if error.code == 400 else 502,
                f"Model runtime returned HTTP {error.code}",
            )
            return
        with upstream:
            self.response_started = True
            self.send_response(upstream.status)
            self.send_header(
                "Content-Type", upstream.headers.get("Content-Type", "application/json")
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.close_connection = True
            self.end_headers()
            while chunk := upstream.read1(65536):
                self.wfile.write(chunk)
                self.wfile.flush()

    def do_POST(self):
        # Drain a bounded POST before replying so Windows preserves the error response.
        try:
            body = self.read_body()
        except (ValueError, OSError):
            self.fail(400, "Expected a bounded request body")
            return
        if not self.authenticated():
            return
        if self.path == "/admin/unload":
            app = self.server
            if not app.active_lock.acquire(timeout=5):
                self.fail(503, "Workstation is busy", retry_after=5)
                return
            try:
                app.runtime.stop()
                self.respond(200, {"status": "idle"})
            finally:
                app.active_lock.release()
            return
        if self.path not in ROUTES:
            self.fail(404, "Unknown endpoint")
            return
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Content-Type must be application/json")
            payload = json.loads(body)
            if not isinstance(payload, dict) or not isinstance(
                payload.get("model"), str
            ):
                raise TypeError("Request must include a registered model ID")
        except (ValueError, TypeError):
            self.fail(
                400, "Expected a valid JSON inference request within the body limit"
            )
            return
        model = self.server.models.get(payload["model"])
        if model is None:
            self.fail(404, "Unknown model ID")
            return
        if model.workload != ROUTES[self.path]:
            self.fail(400, "Model does not support this endpoint")
            return
        app = self.server
        if app.closing.is_set() or not app.active_lock.acquire(timeout=5):
            self.fail(503, "Workstation is busy", retry_after=5)
            return
        try:
            profile = select_profile(app.cache, model, app.host_id)
            settings = model.profiles[profile]
            if "default_thinking" in settings and not any(
                field in payload
                for field in (
                    "enable_thinking",
                    "thinking",
                    "think",
                    "reasoning_effort",
                    "reasoning",
                )
            ):
                template = payload.get("chat_template_kwargs")
                if template is None or (
                    isinstance(template, dict) and "enable_thinking" not in template
                ):
                    payload["chat_template_kwargs"] = {
                        **(template or {}),
                        "enable_thinking": settings["default_thinking"],
                    }
            messages = payload.get("messages")
            supports_images = (
                app.runtime.supports_images_for(model, profile)
                if hasattr(app.runtime, "supports_images_for")
                else True
            )
            if (
                not supports_images
                and isinstance(messages, list)
                and any(
                    isinstance(message, dict)
                    and isinstance(message.get("content"), list)
                    and any(
                        isinstance(part, dict)
                        and part.get("type") in {"image_url", "input_image"}
                        for part in message["content"]
                    )
                    for message in messages
                )
            ):
                self.fail(
                    400,
                    "This fast text model does not support images; select the vision model",
                )
                return
            if app.runtime.active not in {None, model.storage_id}:
                app.runtime.stop()
            checkpoint = app.cache.ensure(model)
            if app.closing.is_set():
                self.fail(503, "Workstation is shutting down", retry_after=5)
                return
            client = app.runtime.start(model, checkpoint, profile, stopping=app.closing)
            LOG.info("Serving %s from profile %s", model.alias, profile)
            if payload.get("stream") and getattr(app.runtime, "stream_usage", False):
                # Studio's Custom provider omits stream_options when proxying a chat.
                # Keep real engine token accounting available to the UI and API clients.
                payload["stream_options"] = {"include_usage": True}
            self.relay(client, payload)
        except (BrokenPipeError, ConnectionResetError):
            LOG.info("Connection ended while serving %s", model.alias)
        except TimeoutError:
            if not self.response_started:
                self.fail(504, "Model inference timed out")
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            LOG.error("Request failed for %s (%s)", model.alias, type(error).__name__)
            if not self.response_started:
                self.fail(502, "Model preparation or inference failed")
        finally:
            app.last_activity = time.monotonic()
            app.active_lock.release()


def serve(args, models, cache):
    api_key = os.environ.get("WORKSTATION_API_KEY", "")
    if (
        len(api_key) < 24
        or not api_key.isascii()
        or not api_key.isprintable()
        or " " in api_key
    ):
        raise ValueError(
            "Set WORKSTATION_API_KEY to a local bearer key of at least 24 characters"
        )
    handler = RotatingFileHandler(
        plain_path(cache.root / "gateway.log"), maxBytes=1024**2, backupCount=3
    )
    logging.basicConfig(
        level=logging.INFO,
        handlers=[handler],
        format="%(asctime)s %(levelname)s %(message)s",
    )
    runtime = (
        SeppiaRuntime(args.seppia)
        if getattr(args, "seppia", None)
        else Runtime(args.llama_server)
    )
    with Gateway(
        args.port,
        models,
        cache,
        runtime,
        api_key,
        evict=args.enable_eviction,
        retention_days=args.retention_days,
        idle_seconds=args.idle_seconds,
    ) as server:

        def shutdown(_signum, _frame):
            server.closing.set()
            threading.Thread(target=server.shutdown, daemon=True).start()

        signal.signal(signal.SIGTERM, shutdown)
        print(
            f"Workstation API listening on http://127.0.0.1:{server.server_port}/v1",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.closing.set()
            locked = server.active_lock.acquire(timeout=10)
            try:
                runtime.stop()
            finally:
                if locked:
                    server.active_lock.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    commands = parser.add_subparsers(dest="action", required=True)
    launch = commands.add_parser("serve")
    engine = launch.add_mutually_exclusive_group(required=True)
    engine.add_argument("--llama-server", type=Path)
    engine.add_argument(
        "--seppia",
        type=Path,
        help="Use a Seppia worker with an FP8 or Seal2 chat profile",
    )
    launch.add_argument("--port", type=int, default=8090)
    launch.add_argument("--idle-seconds", type=int, default=600)
    launch.add_argument("--enable-eviction", action="store_true")
    launch.add_argument("--retention-days", type=int, default=90)
    optimize = commands.add_parser("tune")
    optimize.add_argument("--llama-server", type=Path, required=True)
    optimize.add_argument("--model", required=True)
    optimize.add_argument("--repeat", type=int, default=3)
    optimize.add_argument("--prompt-tokens", type=int)
    optimize.add_argument("--max-vram-mib", type=int)
    cleanup = commands.add_parser("prune")
    cleanup.add_argument("--retention-days", type=int, default=90)
    cleanup.add_argument(
        "--apply", action="store_true", help="Evict the reported stale managed files"
    )
    args = parser.parse_args()
    try:
        models = load_registry(args.registry)
        with Cache(args.cache, bounded(args.workers, 1, 12)).exclusive() as cache:
            if args.action == "serve":
                bounded(args.port, 1024, 65535)
                bounded(args.idle_seconds, 1, 86400)
                bounded(args.retention_days, 1, 3650)
                serve(args, models, cache)
            elif args.action == "prune":
                results = cache.prune(
                    models,
                    retention_days=bounded(args.retention_days, 1, 3650),
                    apply=args.apply,
                )
                print(json.dumps(results, indent=2))
            else:
                model = models[args.model]
                if args.prompt_tokens is not None:
                    if model.workload != "chat":
                        raise ValueError(
                            "Prompt token presets apply only to chat models"
                        )
                    bounded(args.prompt_tokens, 256, model.context - 128)
                if args.max_vram_mib is not None:
                    bounded(args.max_vram_mib, 1, 10**6)
                result = tune(
                    cache,
                    Runtime(args.llama_server),
                    model,
                    repeats=bounded(args.repeat, 2, 20),
                    max_vram_mib=args.max_vram_mib,
                    prompt_tokens=args.prompt_tokens,
                )
                print(json.dumps(result, indent=2, allow_nan=False))
                return 0 if result["winner"] else 1
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        sys.exit(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
