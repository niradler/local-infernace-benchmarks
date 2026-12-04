# 2026-12-04 Initial 4090 Windows Comparison

## Hardware

- OS: Windows 10.0.26300
- GPU: RTX 4090 24 GB
- CPU: i7-14700K
- WSL distro: Ubuntu

## Models

### Chat

- `qwen3.8:latest`
- Actual family: qwen3.5
- Size: 27.3B
- Quant: `Q4_K_M`

### Embedding

- `nomic-embed-text:latest`
- Family: nomic-bert
- Dimension: 768

## Backends

- Ollama `0.40.17` in WSL
- Windows `llama-server` from Unsloth llama.cpp build `12966`
- Unsloth Studio `2026.12.3`

## qwen Tuning Target

- context `32768`
- batch `2048`
- ubatch `2048`
- KV cache `q8_0`
- full GPU offload
- flash attention on
- parallel slots `1`
- speculative `draft-mtp`
- draft max `4`

## qwen3.8 Results

| Test | Unsloth Studio | llama-server | Ollama |
|---|---:|---:|---:|
| Short decode, 256 tokens | 69.5 t/s | 108.9 t/s | 150.4 t/s |
| Prefill around 4k | 2272 t/s | 2348 t/s | 3040 t/s |
| 32K prefill | 2254 t/s | 2304 t/s | 2929 t/s |
| 32K decode, 128 tokens | 59.0 t/s | 96.6 t/s | 119.8 t/s |
| Prefix cache reuse | 4 tok / 93 ms | 4 tok / 94 ms | 4 tok / 78 ms |
| Peak VRAM | 23541 MiB | 23769 MiB | 23383 MiB |
| Tool calls | 7/7 | 7/7 | 7/7 |
| Cold load | 141 s | 164 s | 29.7 s |

## nomic-embed-text Results

| Test | llama-server | Ollama |
|---|---:|---:|
| Cold start | 1.26 s health, 0.40 s first request | 13.43 s wall, 12.52 s load |
| Batch 32 throughput | 122/s | 7.3/s |
| Long prompt first request | 0.067 s | 5.96 s |
| Long prompt second request | 0.027 s | 0.027 s |
| Cosine similar | 0.6888 | 0.689 |
| Cosine different | 0.3523 | 0.352 |

## Important failed attempts

### llama-server invalid 32K decode

- The first long decode prompt reached `33568` tokens
- Context limit was `32768`
- That run failed with HTTP 400 and was discarded

### Unsloth Studio raw blob load

- Studio was first given the raw Ollama blob path
- It treated it like a Transformers path rather than a GGUF load
- The benchmark failed and was discarded

### Unsloth Studio WSL symlink load

- A second attempt used a WSL symlink ending with `.gguf`
- Studio could not open it
- The benchmark failed and was discarded

## Interpretation

- Ollama was fastest on `qwen3.8`
- direct Windows `llama-server` was second
- Unsloth Studio was slowest on `qwen3.8`
- `llama-server` was dramatically faster than Ollama on `nomic-embed-text`

## Fairness notes

- The direct Windows `llama-server` and Unsloth Studio runs read the qwen weights through WSL-backed paths for much of this work, which made cold-load comparisons less fair.
- Later tuning should repeat the `llama-server` run with the model on a native fast Windows path.

## Decision after this round

- Do not delete Ollama models based on this data.
- Cleanup was not approved or executed.
