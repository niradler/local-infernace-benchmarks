# Local Inference Benchmarks

[December9 installed Studio presets and matched Ollama comparison](results/2026-12-09-daily-setups.md): regular Qwen4 vision128K at about200-211tok/s on short prompts, plus fast MTP32K and long256K options. Includes accuracy limitations, verified NVMe paths and idle cleanup.


Choose a model that fits your hardware and a runner that fits your workflow. Use the same benchmark harness across **Ollama**, **llama.cpp’s `llama-server`**, and **Unsloth Studio** to measure chat latency, prefill, decode, embeddings, and device memory. The native llama-server probe also verifies exact context capacity and prefix cache reuse.

## Pick a runner

| Start here if you want… | Runner | What to check |
| --- | --- | --- |
| A quick CLI setup, model pulls, and a local API | **Ollama** | Check the resolved quantization and the actual context and GPU placement. [Ollama CLI docs](https://docs.ollama.com/cli) |
| Exact control over a GGUF, offload, KV cache, batching, and server timings | **llama-server** | Pick a build that supports your model architecture and accelerator. Use it as the reference when isolating runtime settings. [llama-server docs](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) |
| A chat UI, model management, and an OpenAI-compatible endpoint | **Unsloth Studio** | Check the settings on the loaded model, including after an API-triggered switch. For supported GGUFs, Studio can manage the same llama.cpp build as a direct server. [Unsloth Studio docs](https://unsloth.ai/docs) |

## Pick a model

| Workload | Starting point | Measure before switching |
| --- | --- | --- |
| Chat on a laptop or a small GPU | A 3B–8B instruction model in a supported 4-bit quant, with 4K–8K context | End-to-end latency, memory headroom, and output quality on your prompts |
| Coding and tool calls on a 24 GB GPU | A 4-bit 27B-class checkpoint such as **Qwen 27B**, with a 32K starting profile | Successful tool calls, sustained decode, and time spent processing repository context |
| Long documents | A long-context checkpoint such as **Qwen4 35B A3B**, starting with the smallest slot your workload needs | Near-limit retrieval, fresh prefill, prefix replay, and VRAM |
| Search and indexing | A dedicated embedding model such as **Nomic Embed Text** | Warm batch throughput, dimensions, pooling, and retrieval quality |

Model weights, KV cache, and runtime buffers all consume memory. Treat these sizes as starting points and confirm fit on the actual machine. [Model and hardware selection guide](docs/choose-local-inference.md)

## Run your first benchmark

With Python 3.11+ and a local Ollama service running, pull a small model, check your runner version, and use the same tag for a first chat benchmark. Replace `YOUR_VERSION` with the version printed by Ollama.

```text
ollama pull qwen2.5:3b
ollama --version
python scripts/benchmark.py ollama chat --model qwen2.5:3b --version YOUR_VERSION --context 4096 --records 100 --settings "Q4_K_M, 4K context, local" --output results/raw/ollama-3b.json
```

The model is a quick-start fixture. For a framework comparison, serve the **same weights** through each runner and keep the context, prompt, template, and generation budget as close as possible. The backend choices are `ollama`, `llama`, `studio`, `strata`, and generic `openai`. Set `--host` for a custom loopback port, and use the `BENCH_API_KEY` environment variable when authentication is enabled. [Qwen2.5 model tag](https://ollama.com/library/qwen2.5:3b) · [Setup and benchmark commands for each runner](scripts/README.md)

Each run saves its trials and summary to JSON. It records wall latency, reported token counts, available native timing, and sampled GPU memory. A missing native timing stays blank. Embedding runs check the dimensions and a simple cosine ordering. See the [measurement protocol](docs/methodology.md) before comparing runs.

## Tune your setup

1. Capture a baseline with fresh and repeated requests. Cold model load, prompt prefill, and token generation each answer a different performance question.
2. Change one setting per run. Try context length, KV cache type, GPU offload, and batch size while holding the checkpoint and prompts fixed.
3. Compare memory headroom and task reliability alongside speed. Include a near-limit prompt if long context matters and a simple tool call if you use a coding agent.
4. Save the best stable settings and rerun the same benchmark after a model or runtime update.

Use the `quality` workload to save expected answers, raw responses and per-field
diffs. Add `--quality-baseline` to expose regressions hidden by tied total scores,
and explicitly compare thinking modes. For desktop offload trials, set
`--min-free-vram-mib` and, on Windows, `--min-commit-headroom-mib`. Capture resources
before and after with `scripts/resource_snapshot.py`. A faster profile with failed
reasoning remains unqualified. [Native loading, microbatch and quality study](results/2026-12-08-native-loading.md)

December8 follow-up: [optimization matrix](results/2026-12-08-method-matrix.md)
and [method coverage and exclusions](results/2026-12-08-method-coverage.md).
The same Qwen4 GGUF reached336tok/s with MTP and580tok/s with DFlash2 on short
coding streams; full-context memory and quality qualification are separate.
The requested uncensored alternative is installed as Studio alias
`qwen4-uncensored`; [verified setup and usage](docs/unsloth-studio-qwen4.md#verified-uncensored-alternative-december-8).

## Reference results

![Qwen 27B decode and prefill across three runners and warmed Nomic embedding throughput in Studio and Ollama on an RTX 4090](docs/assets/rtx4090-results.svg)

**Reference machine** · RTX 4090 24 GB · i7-14700K · 64 GB RAM · Windows + Ubuntu WSL

| Workload | llama-server | Ollama | Unsloth Studio |
| --- | ---: | ---: | ---: |
| Qwen 27B · short decode, tok/s | **147.60** | 144.52 | 98.38 |
| Qwen 27B · long prefill, tok/s | 2,754.91 | **2,876.21** | 2,776.48 |
| Qwen 27B · long decode, tok/s | **122.50** | 120.69 | 91.18 |
| Qwen 27B · reported VRAM, MiB | **21,360** | 23,016 | 23,250 |
| Qwen 27B · tool calls | 7/7 | 7/7 | 7/7 |
| Nomic Embed Text · repeated F16 batches of 32, inputs/s | — | 70–119 | **301–503** |

The 27B rerun used Qwen3.8 27.3B `Q4_K_M`, targeted a 32K slot, and sent roughly 27.5K tokens in the long prefill test. Runtime builds, templates, storage, and VRAM sampling methods differed. Treat the table as measurements from one machine. [Qwen 27B results and configuration gaps](results/2026-12-05-parity-and-optimization.md)

The embedding row uses the same F16 checkpoint and input batches on Studio and Ollama, with two warm measurements per runner. The direct llama-server fixture from the initial run is reported separately. [Nomic embedding results](results/2026-12-05-nomic-ollama-smoke.md)

### Qwen4 at 256K

| Profile | Fresh 261,632-token request | Prefix replay | Sampled peak device VRAM |
| --- | ---: | ---: | ---: |
| Lazy Engram, automatic expert placement | **51.27 s** | 1.21 s | 23,870 MiB |
| Lazy Engram, four expert layers on CPU | 84.83 s | 1.26 s | **22,384 MiB** |
| Studio-managed, four expert layers on CPU | 82.37 s | 1.24 s | 22,615 MiB |

All three profiles served Unsloth `UD-IQ4_XS` with one 262,144-token slot. They recovered a midpoint code, generated 64 tokens and reported no truncation. Replays reused 261,628 tokens. Offloading four expert layers in the direct runtime saved about **1.45 GiB** of device memory at the cost of slower fresh prefill. The Studio-managed profile had comparable fresh prefill to the four-layer direct profile. [Qwen4 results](results/2026-12-05-qwen4-4090.md)

**Inkling 2 Mini** averaged **113.79 tok/s** with DSpark depth two and **87.72 tok/s** with speculation off in two short Studio probes. The tuned 32K slot retrieved a midpoint code from a 30,050-token prompt. [Inkling Studio results](results/2026-12-05-inkling-2-mini-studio.md)

A Flash Next reference measures short chat in Studio and Strata and checks the cost of filling a 256K slot. [Flash Next results](results/2026-12-05-flash-next-context.md)

## Workstation example

The RTX 4090 example shows how to tune a 256K Qwen4 setup and measure the speed and VRAM tradeoff with your own paths and settings. The cache automation is optional and uses an explicit model allowlist. [Qwen4 workstation example](docs/qwen4-4090.md) · [Studio tuning guide](docs/unsloth-studio-qwen4.md) · [Model cache automation](docs/workstation-model-lifecycle.md)
