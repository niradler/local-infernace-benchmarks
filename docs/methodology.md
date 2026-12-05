# Methodology

## Reproduce a comparison

1. Record the checkpoint hash, runtime version, OS, driver, effective GPU offload, context per slot, batch, KV cache, and speculation settings.
2. Run one backend at a time. Put weights on equivalent storage and record whether weights and filesystem cache were warm.
3. Use the same model files where possible. Keep API templates, thinking controls and embedding pooling visible as sources of difference.
4. Start with at least three sequential trials. Inspect individual results, median and range. The benchmark runner preserves first-request effects.
5. Select a profile against your workload. Compare prefill, decode, memory headroom and output quality before trading quantization or CPU offload for speed.

### Reading the JSON

| Field | Interpretation |
| --- | --- |
| `wall_s` | Client round trip for a complete non-streaming request, including runtime and transport overhead |
| `decode_tps` | Server-reported generation throughput for trials that reach the requested length |
| `prefill_tps` | Native prompt-processing rate when available. Check reported prompt counts and cache policy before comparing |
| `gpu_memory` | Sampled device-wide baseline and peak in MiB, in NVIDIA device order. The sampler can miss spikes and includes other processes |
| `context_cold_prompt` | Fresh prompt processing with server-side cache disabled. This happens after the model is loaded |
| `context_cached_prompt` | Same prompt replay with caching requested. Compare re-evaluated and reused tokens to measure actual benefit |
| `needle_found` | A single synthetic midpoint retrieval check. General long-context or coding quality needs representative tasks |

The common chat harness uses a shared user message and temperature. Ollama uses
its native chat API for timing, calls the model with thinking disabled, and applies
the requested context. Studio and llama-server use OpenAI-compatible chat and
their server configuration controls reasoning and context. Server token counts and
timing are the basis for comparisons. Model-load timing is comparable only with
equivalent startup states. Embedding throughput measures inputs per client second.

## Principles

- Measure prompt processing and decode separately.
- Record exact model, quant, flags, and backend version.
- Keep failed runs in the record if they explain later fixes.
- Prefer one changed variable at a time for tuning.

## Core metrics

For chat models:

- short decode throughput
- medium prompt prefill throughput
- long context prefill throughput
- long context decode throughput
- prefix cache reuse
- peak VRAM
- cold-start latency
- tool-call reliability

For embedding models:

- first request latency
- repeat request latency
- batch throughput
- embedding dimension
- cosine sanity checks

## Practical rules used in this repo

- A long-context decode number is invalid if the model stops after 1 or 2 tokens because the prompt accidentally leads to EOS.
- Prefix-cache tests should verify that the backend only reevaluates a tiny suffix, not the full prompt.
- When comparing backends, align context, batch size, KV cache type, offload level, and speculative decoding as closely as each backend allows.
- Cold-load comparisons are only fair when the model files are read from comparable storage paths.

## First benchmark settings

Chat benchmark alignment target:

- context: `32768`
- batch: `2048`
- ubatch: `2048`
- KV cache: `q8_0`
- parallel slots: `1`
- flash attention: enabled
- speculative decode: MTP with draft max `4`

## Reporting format

Every benchmark result file should include:

- hardware
- software versions
- model paths or identifiers
- launch command or backend settings
- results table
- notes about fairness limits
- problems encountered
- what should be tried next
