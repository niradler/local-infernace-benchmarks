import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request

HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
CHAT_MODEL = os.environ.get("OLLAMA_CHAT_MODEL", "qwen3.8")
EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CTX = int(os.environ.get("BENCH_CTX", "32768"))
BATCH = int(os.environ.get("BENCH_BATCH", "2048"))

phase = "idle"
phase_lock = threading.Lock()
vram_max = {}
stop_vram = False


def set_phase(name):
    global phase
    with phase_lock:
        phase = name
        vram_max.setdefault(name, 0)
    print(f"PHASE {name}", flush=True)


def vram_mib():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        text=True,
        timeout=3,
    )
    return int(out.strip().splitlines()[0])


def vram_loop():
    while not stop_vram:
        try:
            used = vram_mib()
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            time.sleep(0.5)
            continue
        with phase_lock:
            vram_max[phase] = max(vram_max.get(phase, 0), used)
        time.sleep(0.4)


def post(path, payload=None, timeout=1800):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        HOST + path,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {exc.code} {path}: {body[:800]}") from exc
    if not raw:
        return {}
    return json.loads(raw)


def gen_opts(num_ctx, num_predict):
    return {
        "num_ctx": num_ctx,
        "num_predict": num_predict,
        "num_batch": BATCH,
        "num_gpu": 999,
        "temperature": 0,
        "top_k": 20,
        "top_p": 0.95,
        "repeat_penalty": 1,
    }


def rates(obj):
    ev = obj.get("eval_count") or 0
    ed = (obj.get("eval_duration") or 0) / 1e9
    pc = obj.get("prompt_eval_count") or 0
    pd = (obj.get("prompt_eval_duration") or 0) / 1e9
    load = (obj.get("load_duration") or 0) / 1e9
    return {
        "eval_tokens": ev,
        "decode_tps": (ev / ed) if ed else 0,
        "prompt_tokens": pc,
        "prefill_tps": (pc / pd) if pd else 0,
        "load_s": load,
        "prompt_eval_s": pd,
    }


def result(key, value):
    if isinstance(value, float):
        print(f"RESULT {key} {value:.4f}", flush=True)
    else:
        print(f"RESULT {key} {value}", flush=True)


def unload_generate(model):
    post(
        "/api/generate",
        {
            "model": model,
            "prompt": "x",
            "stream": False,
            "keep_alive": 0,
            "options": {"num_predict": 1},
        },
    )


def make_text(chars, seed):
    unit = f"{seed} The quick brown fox jumps over the lazy dog. "
    reps = max(1, chars // len(unit) + 1)
    return (unit * reps)[:chars]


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


def run_chat():
    worker = threading.Thread(target=vram_loop, daemon=True)
    worker.start()
    try:
        set_phase("decode")
        runs = []
        for i in range(2):
            obj = post(
                "/api/generate",
                {
                    "model": CHAT_MODEL,
                    "prompt": "Write the integers from 1 to 400 separated by spaces. Do not stop early.",
                    "stream": False,
                    "think": False,
                    "keep_alive": "30m",
                    "options": gen_opts(CTX, 256),
                },
            )
            stats = rates(obj)
            runs.append(stats["decode_tps"])
            print(f"DECODE run={i+1} tokens={stats['eval_tokens']} tps={stats['decode_tps']:.2f}", flush=True)
        result("ollama_decode_tps", runs[-1])

        set_phase("prefill")
        obj = post(
            "/api/generate",
            {
                "model": CHAT_MODEL,
                "prompt": make_text(16000, "PREFILL") + "\nReply with OK.",
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": gen_opts(CTX, 1),
            },
        )
        stats = rates(obj)
        result("ollama_prefill_tps", stats["prefill_tps"])
        result("ollama_prefill_tokens", stats["prompt_tokens"])

        set_phase("ctx32k")
        prompt32 = make_text(110000, "CONTEXT32K") + "\nReply with OK."
        obj = post(
            "/api/generate",
            {
                "model": CHAT_MODEL,
                "prompt": prompt32,
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": gen_opts(CTX, 1),
            },
        )
        stats = rates(obj)
        result("ollama_32k_prefill_tps", stats["prefill_tps"])
        result("ollama_32k_tokens", stats["prompt_tokens"])

        set_phase("prefix")
        obj = post(
            "/api/generate",
            {
                "model": CHAT_MODEL,
                "prompt": prompt32,
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": gen_opts(CTX, 8),
            },
        )
        stats = rates(obj)
        result("ollama_prefix_prompt_tokens", stats["prompt_tokens"])
        result("ollama_prefix_prefill_tps", stats["prefill_tps"])

        set_phase("decode32k")
        obj = post(
            "/api/generate",
            {
                "model": CHAT_MODEL,
                "prompt": make_text(100000, "DECODE32K") + "\nWrite the integers from 1 to 200 separated by spaces. Do not stop early.",
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": gen_opts(CTX, 128),
            },
        )
        stats = rates(obj)
        result("ollama_32k_decode_tps", stats["decode_tps"])
        result("ollama_32k_decode_tokens", stats["eval_tokens"])
        result("ollama_32k_decode_prompt_tokens", stats["prompt_tokens"])

        set_phase("tools")
        tools = [
            {"type": "function", "function": {"name": "get_weather", "description": "Get the current weather for a city", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}},
            {"type": "function", "function": {"name": "add", "description": "Add two numbers", "parameters": {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}}},
            {"type": "function", "function": {"name": "search", "description": "Search the web", "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
            {"type": "function", "function": {"name": "book_table", "description": "Book a restaurant table", "parameters": {"type": "object", "properties": {"name": {"type": "string"}, "seats": {"type": "integer"}, "time": {"type": "string"}}, "required": ["name", "seats", "time"]}}},
        ]
        passed = 0
        for name, text, expect, fields in tool_cases():
            obj = post(
                "/api/chat",
                {
                    "model": CHAT_MODEL,
                    "messages": [{"role": "user", "content": text}],
                    "stream": False,
                    "think": False,
                    "tools": tools,
                    "options": {"temperature": 0},
                },
            )
            msg = obj.get("message") or {}
            calls = msg.get("tool_calls") or []
            ok = False
            detail = "no_call"
            if expect is None:
                ok = len(calls) == 0
            elif calls:
                fn = calls[0].get("function") or {}
                args = fn.get("arguments") or {}
                ok = fn.get("name") == expect and all(k in args and args[k] not in ("", None) for k in fields)
                detail = f"{fn.get('name')} {args}"
            print(f"TOOL {name} {'PASS' if ok else 'FAIL'} {detail}", flush=True)
            passed += int(ok)
        result("ollama_tools_pass", passed)
        result("ollama_tools_total", len(tool_cases()))
    finally:
        global stop_vram
        stop_vram = True
        worker.join(timeout=1)
        result("ollama_peak_vram_mib", max(vram_max.values()) if vram_max else 0)


def run_embed():
    texts = [
        "The cat sat on the mat.",
        "A kitten rested on the rug.",
        "GPU kernels and token generation performance.",
    ]
    set_phase("embed")
    t0 = time.perf_counter()
    obj = post("/api/embed", {"model": EMBED_MODEL, "input": texts})
    wall = time.perf_counter() - t0
    vectors = obj.get("embeddings") or []
    result("embed_batch3_wall_s", wall)
    if vectors:
        result("embed_dim", len(vectors[0]))


if __name__ == "__main__":
    run_chat()
    try:
        unload_generate(CHAT_MODEL)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"UNLOAD_FAIL {exc}", flush=True)
    try:
        run_embed()
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"EMBED_FAIL {exc}", flush=True)
