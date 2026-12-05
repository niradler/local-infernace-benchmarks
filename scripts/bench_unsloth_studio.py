import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

HOST = os.environ.get("UNSLOTH_STUDIO_HOST", "http://127.0.0.1:8888")
KEY_PATH = Path(os.environ.get("UNSLOTH_STUDIO_KEY_PATH", str(Path.home() / "AppData/Local/Temp/unsloth-bench.key")))
MODEL = os.environ["UNSLOTH_STUDIO_MODEL"]
KEY = KEY_PATH.read_text(encoding="utf-8").strip()


def post(path, payload, timeout=1800):
    req = urllib.request.Request(
        HOST + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {exc.code} {path}: {body[:900]}") from exc


def result(key, value):
    if isinstance(value, float):
        print(f"RESULT {key} {value:.4f}", flush=True)
    else:
        print(f"RESULT {key} {value}", flush=True)


def chat(content, max_tokens):
    t0 = time.perf_counter()
    obj = post(
        "/v1/chat/completions",
        {
            "messages": [{"role": "user", "content": content}],
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "stream": False,
        },
    )
    wall = time.perf_counter() - t0
    return obj, wall


def usage_tps(obj, wall):
    usage = obj.get("usage") or {}
    comp = usage.get("completion_tokens") or 0
    prompt = usage.get("prompt_tokens") or 0
    timings = obj.get("timings") or {}
    return {
        "prompt": prompt,
        "completion": comp,
        "decode_tps": timings.get("predicted_per_second") or ((comp / wall) if wall else 0),
        "prefill_tps": timings.get("prompt_per_second") or ((prompt / wall) if wall and not comp else 0),
        "wall": wall,
    }


def make_text(chars, seed):
    unit = f"{seed} The quick brown fox jumps over the lazy dog. "
    return (unit * (chars // len(unit) + 1))[:chars]


def tool_cases():
    return [
        ("weather", "What is the weather in Haifa right now?", "get_weather", ["city"]),
        ("add", "Use the add tool to add 17 and 25.", "add", ["a", "b"]),
        ("search", "Search the web for Unsloth Studio changelog.", "search", ["query"]),
        ("book", "Book a table for Taylor, 4 seats, at 19:30.", "book_table", ["name", "seats", "time"]),
        ("no_capital", "What is the capital of France? Answer with the city only.", None, []),
        ("no_haiku", "Write a one line haiku about rain. Do not use tools.", None, []),
        ("no_math_plain", "Do not use tools. What is 2+2? Reply with the digit only.", None, []),
    ]


print("PHASE studio_load", flush=True)
t0 = time.perf_counter()
loaded = post(
    "/api/inference/load",
    {
        "model_path": MODEL,
        "max_seq_length": 32768,
        "load_in_4bit": False,
        "gpu_memory_mode": "manual",
        "gpu_layers": 999,
        "n_parallel": 1,
        "n_batch": 2048,
        "n_ubatch": 2048,
        "cache_type_kv": "q8_0",
        "speculative_type": "mtp",
        "spec_draft_n_max": 4,
        "force_reload": True,
        "llama_extra_args": ["--flash-attn", "on"],
    },
    timeout=900,
)
result("studio_load_s", time.perf_counter() - t0)
if isinstance(loaded, dict) and loaded.get("_deferred_error"):
    print("LOAD_FAIL", str(loaded["_deferred_error"])[:800], flush=True)
    raise SystemExit(1)

print("PHASE studio_decode", flush=True)
runs = []
for i in range(2):
    obj, wall = chat("Write the integers from 1 to 400 separated by spaces. Do not stop early.", 256)
    stats = usage_tps(obj, wall)
    runs.append(stats["decode_tps"])
    print(f"DECODE run={i+1} completion={stats['completion']} prompt={stats['prompt']} tps={stats['decode_tps']:.2f} wall={wall:.2f}", flush=True)
result("studio_decode_tps", runs[-1])

print("PHASE studio_prefill", flush=True)
obj, wall = chat(make_text(16000, "PREFILL") + "\nReply with OK.", 1)
stats = usage_tps(obj, wall)
result("studio_prefill_tps", stats["prefill_tps"])
result("studio_prefill_tokens", stats["prompt"])

print("PHASE studio_32k", flush=True)
prompt32 = make_text(110000, "CONTEXT32K") + "\nReply with OK."
obj, wall = chat(prompt32, 1)
stats = usage_tps(obj, wall)
result("studio_32k_prefill_tps", stats["prefill_tps"])
result("studio_32k_tokens", stats["prompt"])

print("PHASE studio_prefix", flush=True)
obj, wall = chat(prompt32, 8)
stats = usage_tps(obj, wall)
result("studio_prefix_prompt", stats["prompt"])
result("studio_prefix_prefill_tps", stats["prefill_tps"])

print("PHASE studio_32k_decode", flush=True)
obj, wall = chat(make_text(100000, "DECODE32K") + "\nWrite the integers from 1 to 200 separated by spaces. Do not stop early.", 128)
stats = usage_tps(obj, wall)
result("studio_32k_decode_tps", stats["decode_tps"])
result("studio_32k_decode_tokens", stats["completion"])
result("studio_32k_decode_prompt", stats["prompt"])

print("PHASE studio_tools", flush=True)
tools = [
    {"type": "function", "function": {"name": "get_weather", "description": "Get the current weather for a city", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}},
    {"type": "function", "function": {"name": "add", "description": "Add two numbers", "parameters": {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}}},
    {"type": "function", "function": {"name": "search", "description": "Search the web", "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "book_table", "description": "Book a restaurant table", "parameters": {"type": "object", "properties": {"name": {"type": "string"}, "seats": {"type": "integer"}, "time": {"type": "string"}}, "required": ["name", "seats", "time"]}}},
]
passed = 0
for name, text, expect, fields in tool_cases():
    try:
        obj = post("/v1/chat/completions", {"messages": [{"role": "user", "content": text}], "tools": tools, "temperature": 0, "max_tokens": 200})
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"TOOL {name} FAIL {exc}", flush=True)
        continue
    msg = ((obj.get("choices") or [{}])[0].get("message") or {})
    calls = msg.get("tool_calls") or []
    ok = False
    detail = "no_call"
    if expect is None:
        ok = len(calls) == 0
    elif calls:
        fn = calls[0].get("function") or {}
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        ok = fn.get("name") == expect and all(k in args and args[k] not in ("", None) for k in fields)
        detail = f"{fn.get('name')} {args}"
    print(f"TOOL {name} {'PASS' if ok else 'FAIL'} {detail}", flush=True)
    passed += int(ok)
result("studio_tools_pass", passed)
result("studio_tools_total", len(tool_cases()))
vram = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], text=True)
result("studio_vram_mib", int(vram.strip().splitlines()[0]))
print("DONE", flush=True)
