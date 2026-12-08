"""Single-request streaming decode measurements on an authenticated loopback API."""

import hashlib
import json
import time
from urllib.request import Request

PROMPTS = {
    "prose": "Write a numbered list of 200 different short sentences about trees, forests and wildlife. Continue until the list is complete.",
    "code": "Implement a complete Python LRU cache with a dictionary and a doubly linked list, type annotations, detailed docstrings, and usage examples. Do not use functools or OrderedDict. Return code only.",
    "reasoning": "Explain how to design a reliable local inference benchmark. Discuss separate prompt processing and decode timing, fresh and cached prompts, speculative acceptance, memory use, reproducibility, and correctness. Give concrete examples for each topic.",
}


def stream_trial(client, model, prompt, generated=512):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "seed": 2741,
        "max_tokens": generated,
        "chat_template_kwargs": {"enable_thinking": False},
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    request = Request(
        client.host + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers=client.headers,
    )
    started = time.perf_counter()
    first = last = first_content = None
    usage, timings = None, None
    content, reasoning = [], []
    finish, done, chunks = None, False, 0
    with client.opener.open(request, timeout=client.timeout) as response:
        while True:
            line = response.readline(1024 * 1024 + 1)
            if len(line) > 1024 * 1024:
                raise ValueError("Oversized SSE line")
            if not line:
                break
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                done = True
                break
            event = json.loads(data)
            if event.get("error"):
                raise ValueError("Server returned a streaming error")
            if event.get("model") not in {None, model}:
                raise ValueError("Streaming server returned a different model")
            if event.get("usage"):
                usage = event["usage"]
            if event.get("timings"):
                timings = event["timings"]
            for choice in event.get("choices", []):
                delta = choice.get("delta") or {}
                text = delta.get("content") or ""
                thought = delta.get("reasoning_content") or delta.get("reasoning") or ""
                if text or thought:
                    now = time.perf_counter() - started
                    first = now if first is None else first
                    last = now
                    chunks += 1
                    if text:
                        first_content = now if first_content is None else first_content
                        content.append(text)
                    if thought:
                        reasoning.append(thought)
                if choice.get("finish_reason") is not None:
                    finish = choice["finish_reason"]
    wall = time.perf_counter() - started
    count = (usage or {}).get("completion_tokens")
    if not done or first is None or type(count) is not int or count < 2:
        raise ValueError(
            "Missing complete stream, output, or server-reported token accounting"
        )
    return {
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "generated_requested": generated,
        "thinking_requested": False,
        "seed_requested": 2741,
        "ttft_s": first,
        "first_content_s": first_content,
        "wall_s": wall,
        "decode_tps_estimate": (count - 1) / (last - first) if last > first else None,
        "end_to_end_output_tps": count / wall,
        "output_chunks": chunks,
        "usage": usage,
        "timings": timings,
        "finish_reason": finish,
        "content": "".join(content),
        "reasoning": "".join(reasoning),
        "timing_note": "Client SSE estimate excludes time to first output. Drafted tokens may arrive in groups; native engine timing is separate.",
    }
