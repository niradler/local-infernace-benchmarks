# Scripts

## Current runners

| Script | Purpose |
| --- | --- |
| `benchmark.py` | Shared chat, embeddings, retrieval and reasoning guard; exact-token llama-server context probe |
| `resource_snapshot.py` | Read-only host/GPU memory evidence and optional running-WSL diagnostics |
| `fetch_qwen4.py` | Download and verify pinned public GGUF shards with resumable ranges |

See `python scripts/benchmark.py --help` for workload and repeat controls. For
Studio and llama-server, obtain the model ID from the server's `/v1/models` list.
On Studio, preload the desired model and use the locally configured key via
`BENCH_API_KEY` if needed. A model mismatch fails the run. Embedding mode requires
a backend serving an embedding model and exposing the matching endpoint.

Use distinct JSON output paths per run. Keep the first trial and later trials
visible when comparing an unloaded backend to an already healthy server. Raw files
are ignored by Git. The exact-token context probe uses the server you specify.
See the [workstation example](../docs/qwen4-4090.md) for one runnable 256K setup.

### Ollama

Start the Ollama app or run `ollama serve` when the service is down. Use
`ollama pull MODEL:TAG`, `ollama show MODEL:TAG`, and `ollama --version` to
download the checkpoint and record the quantization and runtime version. The
[quick start](../README.md#run-your-first-benchmark) uses a small public model.

### llama-server

Start the right build for your model and hardware. In PowerShell, these
commands prompt for a local GGUF and launch a single 4K context slot. Use
`--n-gpu-layers 0` for a CPU-only profile. Record the effective settings from
the startup log, including any reduced GPU placement or context.

```powershell
$weights = Read-Host 'Path to a chat GGUF'
llama-server --version
llama-server -m $weights --alias chat-local --host 127.0.0.1 --port 8080 --ctx-size 4096 --parallel 1 --n-gpu-layers 99
```

From a second shell, replace `YOUR_VERSION` and the settings label with the
values from your own run.

```text
python scripts/benchmark.py llama chat --model chat-local --version YOUR_VERSION --context 4096 --records 100 --settings "GGUF revision and effective flags" --output results/raw/llama-chat.json
```

For the comparable Nomic GGUF, use an embedding-enabled llama-server instance
with mean pooling. Pass the same model ID to the benchmark.

```powershell
$embeddingWeights = Read-Host 'Path to Nomic Embed Text F16 GGUF'
llama-server -m $embeddingWeights --alias nomic-embed-text --host 127.0.0.1 --port 8086 --embedding --pooling mean -c 2048 -b 2048 -ub 2048 --parallel 1
python scripts/benchmark.py llama embed --host http://127.0.0.1:8086 --model nomic-embed-text --version YOUR_VERSION --context 2048 --settings 'F16, mean pooling, batch 32' --output results/raw/llama-nomic.json
```

### Unsloth Studio

Open Studio, select a local model in **Chat**, and record the engine version
and effective load settings. Use the exact ID exposed through
`GET /v1/models`. When required, provide a Studio API key through
`BENCH_API_KEY`. Replace `YOUR_MODEL_ID`, `YOUR_VERSION`, and the settings
label before running the example.

```text
python scripts/benchmark.py studio chat --model YOUR_MODEL_ID --version YOUR_VERSION --context 4096 --records 100 --settings "GGUF revision and effective flags" --output results/raw/studio-chat.json
```

Set `--context` to the Studio slot you actually loaded. This argument records
server context for Studio and direct llama-server. It also sets Ollama's
requested context because Ollama accepts that setting in the benchmark request.
Use `--records` to size the synthetic prefill workload. This count is in
fixture rows and the report records the server's token count.

For a true exact-token capacity test, use the native llama-server endpoint and
the `context` workload. The [Qwen4 example](../docs/qwen4-4090.md) shows how
to test fresh prefill, exact token accounting, and replay on a 256K slot.

## Historical runners

These scripts are the cleaned-up benchmark runners from the first comparison set.

- `bench_ollama.py`
- `bench_llama_server.py`
- `bench_unsloth_studio.py`

## Environment

### Ollama

Optional environment variables:

- `OLLAMA_HOST`
- `OLLAMA_CHAT_MODEL`
- `OLLAMA_EMBED_MODEL`
- `BENCH_CTX`
- `BENCH_BATCH`

Run:

```powershell
py -3 scripts/bench_ollama.py
```

### llama-server

Optional environment variables:

- `LLAMA_SERVER_HOST`

Run:

```powershell
py -3 scripts/bench_llama_server.py
```

To reproduce the historical 27B optimization matrix on Windows, point the matrix
runner at the Qwen 27B GGUF and a CUDA-enabled build with MTP support.

```powershell
pwsh -NoProfile -File scripts/run_llama_matrix.ps1 -ModelPath 'C:\models\qwen3.8-Q4_K_M.gguf' -LlamaServerExe 'C:\llama.cpp\llama-server.exe'
```

### Unsloth Studio

Required environment variables:

- `UNSLOTH_STUDIO_MODEL`

Optional:

- `UNSLOTH_STUDIO_HOST`
- `UNSLOTH_STUDIO_KEY_PATH`

Run:

```powershell
$env:UNSLOTH_STUDIO_MODEL = "C:\path\to\model.gguf"
py -3 scripts/bench_unsloth_studio.py
```

## Output format

### Reasoning and headroom checks

For an already running Strata endpoint (replace the model and version with the
served identity), run the shared reasoning fixtures without modifying the server:

```powershell
python scripts/benchmark.py strata quality --model YOUR_MODEL --version YOUR_VERSION --context 262144 --repeat 1 --settings "same checkpoint; q4_0 KV; both drafters off" --min-free-vram-mib 1536 --min-commit-headroom-mib 4096 --output results/raw/strata-quality.json
```

Use `studio`, `llama`, `openai` or `ollama` for the other backends. Quality defaults
to 384 output tokens, streaming to 512, and other workloads to 64. Add a larger `--generated` budget if
the answers truncate. For OpenAI-compatible endpoints the harness sends
`chat_template_kwargs.enable_thinking=false`; verify that the runtime honors it.
The fixed seed does not guarantee identical outputs across runtimes.

For complex reasoning, explicitly compare `--quality-thinking off` and
`--quality-thinking on` at the same sufficiently large `--generated` budget.
Verify that the engine honors the requested mode. For a candidate, add
`--quality-baseline results/raw/baseline-quality.json` with matching cases and
repetitions. The report lists lost passing fields, improved fields and changed
answers, including wrong-to-wrong changes hidden by a tied score. Fixture prompt
hashes are checked when both reports provide them; missing legacy hashes are
reported as unverified identity. A candidate with incorrect fields still fails
the absolute guard even if `no_field_regressions` is true.

Capture resource evidence before and after a local run:

```powershell
python scripts/resource_snapshot.py --include-wsl --output results/raw/resources-before.json
python scripts/resource_snapshot.py --include-wsl --output results/raw/resources-after.json
```

The optional WSL probe inspects an already running Docker Desktop distro and does
not start a stopped distro, stop containers, clear caches or change settings.
Windows VM working set, Linux available/cache counters and Docker container memory
are recorded separately. Their numbers have different meanings. Each external
probe has a timeout, and existing evidence files are preserved.

Use `BENCH_API_KEY` from an existing secure environment reference for authentication.
The commit floor requires Windows. Both memory floors default to zero (disabled).
GPU selection defaults to NVIDIA index zero and can be changed with `--gpu-index`.
The same floors apply to `chat`, `retrieve`, `context` and `embed`. A floor crossing
or a failed reasoning case produces a nonzero exit and retains the report. Review
`trials[].diffs` and `summary.quality`; do not promote a candidate on aggregate speed
or a tied quality score alone. See [measurement limitations](../docs/methodology.md).

### Short streaming generation and transfer mechanics

For an already loaded OpenAI-compatible model, compare prose, coding and
explanation separately at concurrency one:

```powershell
python scripts/benchmark.py llama stream --model YOUR_MODEL --version YOUR_VERSION --context 262144 --generated 512 --repeat 3 --settings "exact checkpoint and effective runtime flags" --min-free-vram-mib 1536 --min-commit-headroom-mib 4096 --output results/raw/short-streams.json
```

The workload requests thinking off and seed 2741. Each case records first output,
first visible content, total wall time, server-reported output count, raw text and
the client decode-rate estimate. A missing usage record or incomplete stream fails
the run. Drafted tokens can arrive in groups; keep native engine timing separately.
A 256K capacity with a 60-token prompt is a short-input measurement. A capped code
response is a throughput fixture, not an executable coding-quality pass.

In an existing CUDA-enabled PyTorch environment:

```powershell
python scripts/benchmark_transfer.py --output results/raw/transfer.json
```

This alternates pageable/pinned copy order and serial/overlapped copy-plus-GEMM
schedules, checking values and outputs bit for bit. It reports synthetic bandwidth
and pipeline time, not a claimed inference-engine gain. It exits after measurement.
No PyTorch installation or runtime replacement is performed by the script.

When launching a CUDA llama.cpp experiment, require the intended device explicitly
(for example `--device CUDA0`), inspect `--list-devices` in the exact launch
environment, and retain memory evidence. `-ngl all` alone can silently run on CPU
when the CUDA backend's DLL dependencies are missing. The December 8 embedding
study reproduced this and restored the existing Torch CUDA library path before
repeating the GPU experiment.

The scripts print:

- `PHASE ...`
- `RESULT key value`
- tool-call pass/fail lines

That makes the output easy to save into raw logs and easy to parse later.

### Optional Seppia gateway

`workstation_gateway.py ... serve --seppia PATH` launches one lazy Seppia worker using the existing authenticated loopback/cache/idle lifecycle. Use `examples/workstation-4090/seppia-registry.json` for the qualified4090 presets. `--seppia` and `--llama-server` are mutually exclusive. `POST /admin/unload` is authenticated and releases the worker; `/v1/models` exposes allocated context. See [the installed workstation report](../results/2026-12-09-daily-setups.md) for the exact measurements and current Studio connection.
