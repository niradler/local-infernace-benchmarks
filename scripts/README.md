# Scripts

## Current runners

| Script | Purpose |
| --- | --- |
| `benchmark.py` | Same chat and embedding workloads across backends, plus an exact-token llama-server context probe |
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

The scripts print:

- `PHASE ...`
- `RESULT key value`
- tool-call pass/fail lines

That makes the output easy to save into raw logs and easy to parse later.
