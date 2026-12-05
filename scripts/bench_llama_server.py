import json
import os
import subprocess
import urllib.error
import urllib.request

HOST = os.environ.get("LLAMA_SERVER_HOST", "http://127.0.0.1:8080")


def post(path, payload, timeout=1800):
    req = urllib.request.Request(
        HOST + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {exc.code} {path}: {body[:700]}") from exc


def result(key, value):
    if isinstance(value, float):
        print(f"RESULT {key} {value:.4f}", flush=True)
    else:
        print(f"RESULT {key} {value}", flush=True)


def completion(prompt, n_predict):
    return post(
        "/completion",
        {
            "prompt": prompt,
            "n_predict": n_predict,
            "temperature": 0.2,
            "top_k": 20,
            "top_p": 0.95,
            "stream": False,
            "cache_prompt": True,
        },
    )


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


print("PHASE llama_decode", flush=True)
runs = []
for i in range(2):
    obj = completion("Write the integers from 1 to 400 separated by spaces. Do not stop early.", 256)
    t = obj.get("timings") or {}
    runs.append(t.get("predicted_per_second") or 0)
    print(f"DECODE run={i+1} tokens={t.get('predicted_n') or 0} tps={(t.get('predicted_per_second') or 0):.2f}", flush=True)
result("llama_decode_tps", runs[-1] if runs else 0)

print("PHASE llama_prefill", flush=True)
obj = completion(make_text(16000, "PREFILL") + "\nReply with OK.", 1)
t = obj.get("timings") or {}
result("llama_prefill_tps", t.get("prompt_per_second") or 0)
result("llama_prefill_tokens", t.get("prompt_n") or 0)

print("PHASE llama_32k", flush=True)
obj = completion(make_text(110000, "CONTEXT32K") + "\nReply with OK.", 1)
t = obj.get("timings") or {}
result("llama_32k_prefill_tps", t.get("prompt_per_second") or 0)
result("llama_32k_tokens", t.get("prompt_n") or 0)

print("PHASE llama_prefix", flush=True)
obj = completion(make_text(110000, "CONTEXT32K") + "\nReply with OK.", 8)
t = obj.get("timings") or {}
result("llama_prefix_prompt_n", t.get("prompt_n") or 0)
result("llama_prefix_prompt_ms", t.get("prompt_ms") or 0)
result("llama_prefix_prefill_tps", t.get("prompt_per_second") or 0)

print("PHASE llama_32k_decode", flush=True)
obj = completion(make_text(100000, "DECODE32K") + "\nWrite the integers from 1 to 200 separated by spaces. Do not stop early.", 128)
t = obj.get("timings") or {}
result("llama_32k_decode_tps", t.get("predicted_per_second") or 0)
result("llama_32k_decode_tokens", t.get("predicted_n") or 0)
result("llama_32k_decode_prompt_tokens", t.get("prompt_n") or 0)
print("TEXT", (obj.get("content") or "")[:140].replace("\n", " "), flush=True)

print("PHASE llama_tools", flush=True)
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
result("llama_tools_pass", passed)
result("llama_tools_total", len(tool_cases()))
vram = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], text=True)
result("llama_vram_mib", int(vram.strip().splitlines()[0]))
print("DONE", flush=True)
