# Qwen4 inference optimization on one RTX 4090

## Experimental design

The workstation runs Windows, CUDA driver 610.88, an RTX 4090 with 24,564 MiB of device memory, 64 GiB of host memory, and an i7-14700K. The target is one 262,144-token slot with at least 1,536 MiB free at the sampled peak. The model is Qwen4-35B-A3B UD-IQ4_XS. For each native trial, measure fresh prefill and forced-length generation, replay the same prompt, check retrieval and account for all input tokens. A throughput result at 16K does not establish performance or memory headroom with a full 256K prompt. Runs are sequential on a desktop GPU, so report observed ranges and compare captured device-wide memory for each configuration. Two trials are a screening sample and do not support a p95 estimate.

| Test | What changes | Expected mechanism |
| --- | --- | --- |
| Control | Studio llama.cpp with automatic fit, q4_0 KV, lazy Engram, 1024/512 batch, MTP off | Reference point for prefill, decode, and peak memory |
| More VRAM headroom | 3,072 MiB load-time fit target instead of 2,560 MiB | Moves some expert weights to host memory and reduces pressure on the desktop |
| GPU expert cache | Up to 384 MiB cache at the same fit target and at a higher target | Reuses hot CPU-resident experts on GPU. Allocation can compete with inference headroom |
| CPU handling of cache misses | 50% CPU miss fraction compared with the unchanged bounded cache | Changes the mix of host compute and device uploads while holding the requested cache size constant |
| KV precision | q8_0 instead of q4_0 | Uses more memory for cached attention state and changes precision and kernel work |
| Larger logical batch | 2,048 instead of 1,024 | Changes how prompt tokens are grouped while holding microbatch constant |
| Larger microbatch | 1,024 instead of 512 | Changes physical prefill chunk size and workspace |
| MTP decoding | Embedded drafter depth two and four | Verifies multiple proposed tokens together. Measure gains and memory at matched prompts |
| Attention kernel and F16 KV | F16 KV with Flash Attention enabled and disabled | Separates attention kernel selection from the use of quantized KV state |
| Static CPU expert placement | Pin six expert layers to CPU | Checks a manual placement baseline against the startup memory fitter |
| Strata | Version 0.2.28 with CUDA Qwen4 engine 0.1.75.1 | Reuse the existing Unsloth GGUF and compare the headless inference path. Strata generates derived runtime files from the original quantized weights |

## Measurements

Each experiment gets a Markdown entry with requested settings, measurements, and memory-floor results. Local raw records stay under `results/raw`. The prior desktop fitting and 384 MiB cache results are preserved in the [Studio runbook](../../docs/unsloth-studio-qwen4.md).

- [Article brief](article-brief.md) has the narrative, publishable numbers, evidence links, and comparison limits.
- [Studio runtime and workstation handoff](studio-runtime-handoff.md) records the saved profile, runtime switching, and idle-cleanup settings.
- [Strata vision follow-up](strata-vision.md) verifies the local projector, Studio image proxy, text performance, and current managed-engine blocker.
- [Headless Strata with native MTP off and suffix lookup active](same-gguf-20261207-strata.md) completed the 16K and near-256K probes.
- [Headless Strata with both drafter paths off](no-draft-20261207-strata.md) passed both workloads with zero draft tokens.
- [Studio text-only initial comparison](no-draft-20261207-studio.md) passed 16K retrieval. Its smaller load-time reserve crossed the desktop VRAM floor and the 256K probe was skipped.
- [Comparison and memory correction](comparison.md) summarizes the identical-input Strata/Studio result and the Studio placement matrix.
- [Hypothesis ledger](hypotheses.md) tracks H1–H24 and identifies which claims the workstation data can substantiate.
- [Dense metadata graph](dense-graph.md) tested H1 directly and measured the parameter-residency and CPU cost tradeoff for H2.
- [Qwen4 router trace](route-trace.md) compares cache policies, route prediction, expert co-activation layout, and scheduler behavior on held-out requests.
- [Engram row locality](engram-locality.md) replays the native hash and real tokenizer output to assess a separate sparse table cache.
- [CUDA transfer overlap](transfer-overlap.md) measures serialized and double-buffered execution on the 4090.
- [Quality guard](quality.md) defines three independently scored reasoning fixtures, including a long-context task.
- [Optimization map](optimization-map.md) covers runtime and hardware methods beyond the Qwen4 matrix.
- [Wez, PickleEngine, and the coding harness](blackwell-engine-and-harness.md) checks which published results and optimization methods transfer to the workstation.

## Wider research

The workstation matrix covers runtime placement, memory tiering, batching, precision, speculative decoding, prompt caching, and cross-engine comparison. The follow-on research records other optimization families and the hardware, model, or workload changes needed to test them fairly.
