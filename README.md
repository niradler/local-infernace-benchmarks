# local-infernace-benchmarks

Benchmarks, scripts, and notes for comparing local inference backends on real hardware.

This repo started from a Windows + RTX 4090 machine comparing:

- Ollama in WSL
- `llama-server` on Windows
- Unsloth Studio on Windows

The first benchmark set covers:

- `qwen3.8` for chat/tool calling
- `nomic-embed-text` for embeddings

## Why this repo exists

Most local inference advice online is:

- tied to one framework
- missing exact flags
- missing failed attempts
- missing hardware context
- missing reproducible scripts

This repo keeps all of that together:

- the exact scripts used
- the exact hardware/software setup
- benchmark results step by step
- what failed and why
- what tuning changes helped or did not help

## Repo layout

- `scripts/`
  Benchmark runners
- `results/`
  Published benchmark runs and comparison notes
- `docs/`
  Methodology and optimization notes

## Current headline results

On this first hardware set:

- Ollama was fastest on `qwen3.8`
- direct Windows `llama-server` was second
- Unsloth Studio was slowest on `qwen3.8`
- `llama-server` was much faster than Ollama on `nomic-embed-text`

See:

- `results/2026-12-04-initial-4090-windows.md`

## Reproducibility goals

Each benchmark run should record:

- OS
- GPU
- CPU
- model
- quantization
- backend version
- launch flags
- context
- batch and ubatch
- KV cache type
- prompt processing throughput
- decode throughput
- peak VRAM
- cold-start behavior
- tool-call reliability when relevant

## Current script scope

The scripts in this repo are based on the original benchmark code used in the first comparison run.

They currently assume:

- Windows host
- NVIDIA GPU
- `nvidia-smi`
- local Ollama / llama-server / Unsloth Studio endpoints

They are intended to be understandable and easy to modify, not packaged as a generic benchmark framework yet.

## Quick start

1. Install the backend you want to test.
2. Adjust the paths and ports in the script you want to run.
3. Launch the backend with the documented flags.
4. Run the matching benchmark script.
5. Save the output into a new file under `results/`.

## First comparison set

Published here:

- `results/2026-12-04-initial-4090-windows.md`

## License

MIT
