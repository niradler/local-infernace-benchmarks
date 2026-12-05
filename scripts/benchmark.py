"""Measure local inference using the same workloads on supported HTTP backends."""

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

DEFAULT_PORTS = {"llama": 8080, "ollama": 11434, "studio": 8888}
EMBED_INPUTS = [
    "search_document: A cat is sleeping in the sun.",
    "search_document: A kitten naps in a sunny place.",
    "search_document: The truck hauls steel beams.",
]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, host, token, timeout):
        url = urlsplit(host)
        if (
            url.scheme != "http"
            or url.hostname not in {"127.0.0.1", "localhost", "::1"}
            or url.username
            or url.password
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError(
                "Use an HTTP loopback origin, such as http://127.0.0.1:8080"
            )
        self.host = host.rstrip("/")
        self.headers = {"Content-Type": "application/json"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self.timeout = timeout
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, route, payload=None, *, method=None):
        data = None if payload is None else json.dumps(payload).encode()
        request = Request(
            self.host + route, data=data, headers=self.headers, method=method
        )
        started = time.perf_counter()
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                result = json.load(response)
        except HTTPError as error:
            raise ValueError(f"{route} returned HTTP {error.code}") from None
        return result, time.perf_counter() - started


def gpu_memory():
    try:
        output = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            timeout=3,
            text=True,
        )
        return [int(value) for value in output.splitlines()]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


@contextmanager
def sample_gpu():
    baseline = gpu_memory()
    samples = {
        "baseline_mib": baseline,
        "peak_mib": baseline.copy(),
        "count": int(bool(baseline)),
    }
    stop = threading.Event()

    def sample():
        while not stop.wait(0.5):
            values = gpu_memory()
            if values and len(values) == len(samples["peak_mib"]):
                samples["peak_mib"] = list(map(max, zip(samples["peak_mib"], values)))
                samples["count"] += 1

    monitor = threading.Thread(target=sample)
    if baseline:
        monitor.start()
    try:
        yield samples
    finally:
        stop.set()
        if baseline:
            monitor.join()


def rate(count, seconds):
    return count / seconds if count and seconds and seconds > 0 else None


def chat_trial(client, args, prompt, limit):
    messages = [{"role": "user", "content": prompt}]
    payload = {"model": args.model, "messages": messages, "stream": False}
    if args.backend == "ollama":
        payload.update(
            think=False,
            options={"num_ctx": args.context, "num_predict": limit, "temperature": 0},
        )
        result, wall = client.request("/api/chat", payload)
        if result.get("model") not in {args.model, f"{args.model}:latest"}:
            raise ValueError("Ollama reported a different model")
        count = result.get("eval_count")
        input_count = result.get("prompt_eval_count")
        decode = rate(count, result.get("eval_duration", 0) / 1e9)
        prefill = rate(input_count, result.get("prompt_eval_duration", 0) / 1e9)
        load_seconds = result.get("load_duration", 0) / 1e9
    else:
        payload.update(max_tokens=limit, temperature=0, cache_prompt=False)
        result, wall = client.request("/v1/chat/completions", payload)
        if result.get("model") != args.model:
            raise ValueError(
                f"Server model differs from --model ({result.get('model')!r})"
            )
        usage = result.get("usage") or {}
        timing = result.get("timings") or {}
        count, input_count = usage.get("completion_tokens"), usage.get("prompt_tokens")
        decode, prefill = (
            timing.get("predicted_per_second"),
            timing.get("prompt_per_second"),
        )
        load_seconds = None
    return {
        "wall_s": wall,
        "prompt_tokens_reported": input_count,
        "generated_tokens": count,
        "decode_tps": decode if count is not None and count >= limit else None,
        "prefill_tps": prefill,
        "load_s": load_seconds,
    }


def bench_chat(client, args):
    short = "Write a numbered list of 100 short sentences about trees. Continue until the list is complete."
    long = " ".join(
        f"Record {i} documents an observation about urban trees."
        for i in range(args.records)
    )
    for i in range(args.repeat):
        for phase, prompt, limit in (
            ("decode", short, args.generated),
            ("prefill", long, 1),
        ):
            # Change the first user tokens to limit prefix reuse across trials.
            trial = chat_trial(client, args, f"Trial {i} {phase}.\n{prompt}", limit)
            yield {"phase": phase, "trial": i + 1, **trial}


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))


def bench_embed(client, args):
    for i in range(args.repeat):
        inputs = EMBED_INPUTS + [
            f"search_document: Record {j} in trial {i}." for j in range(args.batch - 3)
        ]
        if args.backend == "ollama":
            result, wall = client.request(
                "/api/embed", {"model": args.model, "input": inputs, "truncate": False}
            )
            vectors = result["embeddings"]
        else:
            result, wall = client.request(
                "/v1/embeddings", {"model": args.model, "input": inputs}
            )
            rows = sorted(result["data"], key=lambda row: row["index"])
            if [row["index"] for row in rows] != list(range(len(inputs))):
                raise ValueError("Missing or duplicated embedding indices")
            vectors = [row["embedding"] for row in rows]
        if result.get("model") not in {args.model, f"{args.model}:latest"}:
            raise ValueError("Embedding server reported a different model")
        if len(vectors) != len(inputs) or not all(
            len(vector) == len(vectors[0])
            and all(map(math.isfinite, vector))
            and any(vector)
            for vector in vectors
        ):
            raise ValueError("Invalid embedding count, dimensions or values")
        similar, different = (
            cosine(vectors[0], vectors[1]),
            cosine(vectors[0], vectors[2]),
        )
        yield {
            "phase": "embed",
            "trial": i + 1,
            "wall_s": wall,
            "items": len(inputs),
            "items_per_s": rate(len(inputs), wall),
            "dimension": len(vectors[0]),
            "cosine_similar": similar,
            "cosine_different": different,
            "sanity_passed": similar > different,
        }


def tokenize(client, content):
    result, _ = client.request("/tokenize", {"content": content, "add_special": False})
    return result["tokens"]


def bench_context(client, args):
    props, _ = client.request("/props")
    context = props["default_generation_settings"]["n_ctx"]
    if context != args.context:
        raise ValueError(f"Server slot has {context} tokens, expected {args.context}")
    models, _ = client.request("/v1/models")
    if args.model not in [entry["id"] for entry in models["data"]]:
        raise ValueError("Configured model alias is missing from the server")
    target = args.prompt_tokens or context - max(512, args.generated + 8)
    prefix = tokenize(
        client, "Read these inventory entries. Remember the depot verification code.\n"
    )
    needle = tokenize(client, "\nThe depot verification code is cobalt-lantern-4917.\n")
    suffix = tokenize(
        client, "\nQuestion: What is the depot verification code?\nAnswer:"
    )
    corpus = "\n".join(
        f"Inventory entry {i}: aisle {i % 97}, shelf {i % 13}, count {i % 101}."
        for i in range(4096)
    )
    filler = tokenize(client, corpus)
    remaining = target - len(prefix) - len(needle) - len(suffix)
    filler = (filler * math.ceil(remaining / len(filler)))[:remaining]
    position = remaining // 2
    prompt = prefix + filler[:position] + needle + filler[position:] + suffix
    for i in range(args.repeat):
        for phase in ("context_cold_prompt", "context_cached_prompt"):
            cached = phase == "context_cached_prompt"
            response, wall = client.request(
                "/completion",
                {
                    "prompt": prompt,
                    "n_predict": args.generated,
                    "temperature": 0,
                    "cache_prompt": cached,
                    "ignore_eos": True,
                },
            )
            timing = response["timings"]
            processed = timing["prompt_n"]
            reused = timing.get("cache_n")
            if reused is None:
                raise ValueError("Server omitted native cache token accounting")
            emitted = timing["predicted_n"]
            if (
                response.get("truncated") is not False
                or abs(processed + reused - target) > 1
                or (not cached and abs(processed - target) > 1)
                or emitted < args.generated
            ):
                raise ValueError(
                    "Context probe failed token accounting, truncation or decode-length validation"
                )
            yield {
                "phase": phase,
                "trial": i + 1,
                "slot_context": context,
                "prompt_tokens": target,
                "processed_tokens": processed,
                "reused_tokens": reused,
                "generated_tokens": emitted,
                "prefill_s": timing["prompt_ms"] / 1000,
                "decode_tps": timing["predicted_per_second"],
                "prefill_tps": timing["prompt_per_second"] if not cached else None,
                "wall_s": wall,
                "needle_found": "cobalt-lantern-4917"
                in response.get("content", "").lower(),
            }


def summarize(trials):
    summary = {}
    for phase in dict.fromkeys(trial["phase"] for trial in trials):
        rows = [trial for trial in trials if trial["phase"] == phase]
        summary[phase] = {"trials": len(rows)}
        for key in ("wall_s", "prefill_tps", "decode_tps", "items_per_s"):
            values = [row[key] for row in rows if row.get(key) is not None]
            if values:
                summary[phase][key] = {
                    "median": statistics.median(values),
                    "min": min(values),
                    "max": max(values),
                    "samples": len(values),
                }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=DEFAULT_PORTS)
    parser.add_argument("workload", choices=("chat", "embed", "context"))
    parser.add_argument(
        "--model", required=True, help="model ID advertised by the server"
    )
    parser.add_argument("--host")
    parser.add_argument(
        "--version", required=True, help="runtime version/build under test"
    )
    parser.add_argument(
        "--settings",
        required=True,
        help="quant, revision and effective flags, without secrets",
    )
    parser.add_argument("--context", type=int, default=32768)
    parser.add_argument(
        "--prompt-tokens", type=int, help="exact prompt length for the context workload"
    )
    parser.add_argument(
        "--records", type=int, default=340, help="synthetic rows for chat prefill"
    )
    parser.add_argument("--generated", type=int, default=64)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument(
        "--batch", type=int, default=32, help="embedding items per request"
    )
    parser.add_argument(
        "--timeout", type=int, default=1800, help="HTTP timeout in seconds"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="new JSON file; existing files are preserved",
    )
    args = parser.parse_args()
    if args.workload == "context" and args.backend != "llama":
        parser.error("Exact-token context probes require llama-server native endpoints")
    if args.prompt_tokens is not None and (
        args.workload != "context"
        or not 1024 <= args.prompt_tokens < args.context - args.generated - 8
    ):
        parser.error(
            "--prompt-tokens requires the context workload and room for generated tokens"
        )
    context_minimum = 1 if args.workload == "embed" else 4096
    if not (
        1 <= args.repeat <= 30
        and 1 <= args.generated <= 4096
        and 1 <= args.records <= 50000
        and context_minimum <= args.context <= 1048576
        and (args.workload == "embed" or args.generated + 128 < args.context)
        and 3 <= args.batch <= 512
        and args.timeout > 0
    ):
        parser.error("Invalid repeat, generated, records, context, batch or timeout")
    token = os.environ.get("BENCH_API_KEY", "")
    client = Client(
        args.host or f"http://127.0.0.1:{DEFAULT_PORTS[args.backend]}",
        token,
        args.timeout,
    )
    workload = {"chat": bench_chat, "embed": bench_embed, "context": bench_context}[
        args.workload
    ]
    report = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "os": platform.platform(),
        "backend": args.backend,
        "workload": args.workload,
        "model": args.model,
        "version": args.version,
        "settings": args.settings,
        "context_requested": args.context,
        "status": "running",
        "trials": [],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output, sample_gpu() as gpu:
        try:
            for result in workload(client, args):
                report["trials"].append(result)
                print(json.dumps(result, allow_nan=False), flush=True)
            report["status"] = "complete"
        except (OSError, ValueError, KeyError) as error:
            report["status"] = "failed"
            report["error"] = str(error)
            raise
        finally:
            report["gpu_memory"] = gpu.copy()
            report["summary"] = summarize(report["trials"])
            json.dump(report, output, indent=2, allow_nan=False)
            output.write("\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
