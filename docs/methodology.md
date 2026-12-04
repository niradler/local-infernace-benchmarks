# Methodology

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
