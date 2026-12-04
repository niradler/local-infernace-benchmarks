# 2026-12-05 Parity + Optimization Pass

## Scope

Goals:

- maximize throughput on this hardware
- verify how close configuration parity is across Ollama, direct `llama-server`, and Unsloth Studio
- test optimization ideas from:
  https://docs.bswen.com/blog/2026-03-15-llamacpp-optimization-speed/

Model in this pass:

- `qwen3.8` (`Q4_K_M`) chat benchmark set

Hardware:

- Windows 10.0.26300
- RTX 4090 24 GB
- i7-14700K

## What was held constant

Target tuning for all backends:

- context: `32768`
- batch: `2048`
- ubatch: `2048`
- KV cache: `q8_0` (except one matrix variant)
- flash attention: on
- speculative: MTP, draft max `4`
- parallel slots: `1`
- full GPU offload intent

## Config parity validation (evidence)

### Direct llama-server

From `scripts/run_llama_matrix.ps1` baseline launch:

- `--parallel 1`
- `-c 32768`
- `-b 2048 --ubatch-size 2048`
- `--cache-type-k q8_0 --cache-type-v q8_0`
- `--spec-type draft-mtp --spec-draft-n-max 4`
- `--flash-attn on`
- `-ngl 999`
- `--jinja`

### Ollama

From `\\wsl$\Ubuntu\tmp\ollama-bench-serve.log`:

- env: `OLLAMA_CONTEXT_LENGTH=32768`, `OLLAMA_KV_CACHE_TYPE=q8_0`,
  `OLLAMA_FLASH_ATTENTION=true`, `OLLAMA_NUM_PARALLEL=1`
- launch command includes:
  `-c 32768 -np 1 --spec-type draft-mtp --spec-draft-n-max 4`
  `--cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on -b 2048 -ub 2048 -ngl 999`

### Unsloth Studio

From `C:\Users\nirad\.unsloth\studio\logs\server\server-20261205-005414-pid45904.log`:

- detected local GGUF model
- KV cache type `q8_0`
- spec decoding `draft-mtp`
- launch command includes:
  `--parallel 1 -c 32768 --batch-size 2048 --ubatch-size 2048 --gpu-layers 999`
  `--cache-type-k q8_0 --cache-type-v q8_0 --spec-type draft-mtp --spec-draft-n-max 4 --flash-attn on`

### Remaining parity gaps

Perfect parity is still not possible:

- Studio forces additional runtime behavior (`--reasoning on`, `--chat-template-kwargs {"preserve_thinking": true}` in this run).
- Ollama uses its own serving wrapper and template path (`--no-jinja --chat-template chatml` in its internal command).
- Studio run includes `--mmproj` in its launch path.

Conclusion:

- Core performance knobs were aligned.
- Template/reasoning wrapper behavior still differs by backend.

## llama-server optimization matrix

Raw log:

- `results/raw/llama-matrix-20261205-004315.txt`

### Variants tested

1. `baseline`
2. `ot_cpu` (`-ot per_layer_token_embd=CPU`)
3. `load_mode_none` (`--load-mode none`)
4. `load_mode_mlock` (`--load-mode mlock`)
5. `kv_q8_q4` (`--cache-type-v q4_0` + `-ot per_layer_token_embd=CPU`)

### Results summary

| Variant | Decode 256 t/s | 32K Prefill t/s | 32K Decode t/s | Peak VRAM MiB |
|---|---:|---:|---:|---:|
| baseline | 147.60 | 2754.91 | 122.50 | 21360 |
| ot_cpu | 147.44 | 2762.75 | 122.05 | 21355 |
| load_mode_none | 142.20 | 2762.63 | 122.66 | 21331 |
| load_mode_mlock | 142.70 | 2757.55 | 122.83 | 21354 |
| kv_q8_q4 | 141.87 | 2756.16 | 120.25 | 21100 |

All variants kept tool calls at `7/7`.

Best overall configuration for this benchmark:

- `baseline`

Why:

- highest short decode throughput
- very strong 32K decode throughput
- no reliability regressions

## Cross-backend rerun with aligned settings

### Ollama (rerun)

- decode 256: `144.52 t/s`
- prefill: `2913.48 t/s` (`3640` tokens)
- 32K prefill: `2876.21 t/s` (`27519` tokens)
- 32K decode: `120.69 t/s`
- peak VRAM: `23016 MiB`
- tools: `7/7`

### Direct llama-server (best matrix baseline)

- decode 256: `147.60 t/s`
- prefill: `2783.44 t/s` (`3628` tokens)
- 32K prefill: `2754.91 t/s` (`27507` tokens)
- 32K decode: `122.50 t/s`
- peak VRAM: `21360 MiB`
- tools: `7/7`

### Unsloth Studio (rerun, timings from llama-server log)

- decode 256: `98.38 t/s` (second decode run in server log)
- prefill: `2794.23 t/s` (`3638` tokens)
- 32K prefill: `2776.48 t/s` (`27517` tokens)
- 32K decode: `91.18 t/s`
- peak VRAM: `23250 MiB`
- tools: `7/7`

## Interpretation

- In this controlled rerun, direct `llama-server` slightly beat Ollama on decode and 32K decode.
- Ollama still led on prefill throughput.
- Unsloth Studio remained significantly slower on decode despite aligned core flags.
- The optimization post helped frame testing order, but one recommendation (`--no-mmap`) was not supported by this llama build and had to be replaced by load-mode variants.

## Next step

Run the same framework and reporting format on:

- `Qwen4-35B-A3B-UD-IQ4_XS.gguf`

with the proposed command family, then compare against these baseline numbers.
