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
| `gpu_memory` | Sampled device-wide baseline and peak used MiB, and baseline and minimum free MiB, in NVIDIA device order. Use `min_free_mib` for headroom. Total minus used includes driver-reserved memory. Sampling can miss spikes and includes other processes |
| `context_cold_prompt` | Fresh prompt processing with server-side cache disabled. This happens after the model is loaded |
| `context_cached_prompt` | Same prompt replay with caching requested. Compare re-evaluated and reused tokens to measure actual benefit |
| `needle_found` | A single synthetic midpoint retrieval check. General long-context or coding quality needs representative tasks |
| `retrieval_passed` | The OpenAI-compatible `retrieve` workload recovered the opening, midpoint, and final codes in order |
| `cached_tokens_reported` | The OpenAI endpoint's reported prefix reuse. A blank value means the endpoint omitted this metric |

The common chat harness uses a shared user message and temperature. Ollama uses
its native chat API for timing, calls the model with thinking disabled, and applies
the requested context. Studio and llama-server use OpenAI-compatible chat and
their server configuration controls reasoning and context. Server token counts and
timing are the basis for comparisons. Model-load timing is comparable only with
equivalent startup states. Embedding throughput measures inputs per client second.

## Compare alternative local engines

Use `openai retrieve --host http://127.0.0.1:PORT` for any local server that exposes `/v1/chat/completions`, including an engine connected to Studio as a custom provider. Run the same workload through `studio retrieve` against Studio. Set the same `--records`, `--generated`, `--context`, and `--min-prompt-tokens` with both. Adjust the row count against the reference tokenizer before running the comparison. Require all three codes and enough reported prompt tokens before comparing latency. Record the underlying model and weight hashes, because different chat templates can change token counts even with identical input text.

The first request in each pair varies the opening text across trials. Set `--run-label` when rerunning on an already loaded engine so an older prompt does not warm the first request. The second sends the identical request. If the backend supports `chat_template_kwargs`, `--disable-thinking` makes this a short-answer check and leaves the output budget for the codes. Align thinking mode across the engines under test. Use the native `llama context` probe to confirm exact capacity, truncation status, and actual reused tokens when available. `retrieve` measures client latency and retrieval across APIs. It relies on the server's usage reports.

For a GPU that also drives the desktop, set an explicit target for free device memory and measure the peak **during the full prompt and generation**. Test contenders sequentially with the same background GPU workload. Record RAM and WDDM shared GPU memory when available, especially when throughput collapses near the VRAM limit. Treat a load-time reserve as a placement target and verify it during inference. Studio's load planner, exact-prefix caching, and engine-level expert caching should be measured as separate features.

### Studio and Strata

Start with one slot, the same input and output budgets, and matching checkpoint hashes where both engines can use the same weights. Record the weight format, vision placement, context length, KV format, speculation and desktop headroom. Compare a fresh long prompt, its exact replay, and a short coding prompt that generates enough tokens to measure decode. Sweep one setting at a time and select the fastest profile that passes retrieval and the peak-memory floor.

| Technique | Studio Qwen4 baseline | Strata's documented approach |
| --- | --- | --- |
| Expert placement | llama.cpp fits CPU and GPU placement at startup | Engine profiles and caches individual experts. Some configurations adapt placement during the conversation and compute misses on the CPU |
| Large lookup tensor | Lazy mmap reads Engram rows from SSD | The SSD holds the PLE/Engram table, separate from the expert pool |
| Long-context state | A fixed 256K slot with `q4_0` KV | Supports partial KV residency in VRAM and keeps the rest in pinned RAM |
| Speedups on repeated work | Exact-prefix reuse. Benchmark Qwen4 with MTP off first | Conversation-state reuse and MTP are supported, depending on the model and configuration |

Strata's Qwen4 recipes use a separate headless engine. Its HTTP API can serve a Studio Custom connection. The same-shard workstation comparison generated a derived Strata pack and matched input, output, and KV precision. Placement, prefill execution and KV residency varied by engine. The community RTX 3090 report used MTP, int8 KV, two slots, and prompts up to 100K tokens. [RTX 4090 comparison](../results/2026-12-07-qwen4-optimization/comparison.md), [Strata architecture](https://github.com/Niko1221/Strata/blob/main/docs/HOW_IT_WORKS.md), [Qwen4 engine recipe](https://github.com/Niko1221/Strata/blob/main/docs/QWEN4_35B.md), [RTX 3090 community report](https://github.com/Niko1221/Strata/issues/8243)

## Principles

### Quality and memory acceptance gates

Run `quality` alongside speed tests on each candidate. It sends the same three
deterministic reasoning fixtures (fixed seed 2741, temperature zero, thinking
disabled) and grades the last complete JSON object. The report saves raw answers,
expected and actual fields, individual checks and diffs. A truncated answer or any
failed field makes the command exit nonzero after saving all three cases per
repetition. This is a small absolute correctness screen, not a general model
evaluation. A baseline that fails must remain visibly failed; matching its total
score does not establish quality or justify a new constraint violation.

`strata` uses the same OpenAI-compatible requests and native response timing parser
as `openai`, defaulting to port 8891. Disable both suffix and prompt-lookup drafting
in the server configuration for a speculation-off comparison; the harness does not
change server launch flags. Record effective flags in `--settings`.

Set `--min-free-vram-mib 1536 --gpu-index 0` for the workstation desktop floor.
On Windows, also set `--min-commit-headroom-mib 4096` as an initial experiment
budget. Commit headroom is `CommitLimit - CommitTotal` from `GetPerformanceInfo`,
which is different from available physical RAM. The report includes baseline
commit/physical-memory data, minimum sampled commit headroom and thresholds.
Use measured requirements to choose a different commit floor where appropriate.

Requested floors fail closed when the required telemetry is unavailable. Checks
run before the workload, between completed requests, and after monitor shutdown.
A crossed floor stops subsequent requests and preserves a failed JSON report.
This does not interrupt a request already in progress or prevent an allocation
failure. Sampling is approximately every 0.5 seconds plus query time, with a final
sample; brief spikes can be missed. GPU measurements remain device-wide. The GPU
index is NVIDIA device order, not a remapped CUDA index. Commit sampling is
Windows-only; an unset floor is disabled, and missing data is not a passing result.

For tuning, compare repeated A/A baselines before A/B changes, including a final
fresh-load confirmation. Use the same checkpoint, KV precision, template, context,
input/output budgets, concurrency, thinking mode and speculation. Keep cold model
load, fresh prompt and exact-prefix replay separate. Accept a speed difference only
when it exceeds observed run-to-run variation and passes quality and memory checks.
Our non-streaming `wall_s` is not TTFT; use a separately qualified streaming
benchmark for time to first token and inter-token latency.

### Preflight, diagnostics and cleanup

Save `scripts/resource_snapshot.py` output before loading a model and after stopping
the benchmark-owned server. With `--include-wsl`, distinguish Windows WSL private
commit/working set from Linux memory and container allocations. WSL's configured
memory limit is a maximum; a running distribution is not proof that its displayed
VM footprint is live application memory. Observe reclaim and guest counters before
proposing a restart or configuration change.

For loading-mode trials, budget runtime allocations and temporary host/GPU backing
as well as weight-file bytes. A static file-size check alone failed to predict
the non-mmap startup peak in the December 8 study. Preserve rejected loads and
their sampled minima; stop the sweep on a floor crossing. Resource sampling can
detect pressure without preventing an allocation burst between checks.

Separate diagnostic measurements from qualification. A profile with a failed
reasoning guard may still be measured for capacity and speed, clearly marked
unqualified. Never promote it or describe the benchmark as a quality pass. This
lets independent questions be answered without suppressing failed checks.

Stop only the process owned by the experiment. Wait for its exit, verify its port
is closed, and save post-stop GPU and host counters. Keep unrelated services and
the existing persistent model profile intact. Device-wide counters may vary with
desktop activity; process exit and listener closure are required cleanup evidence.

[Measured loading, microbatch and thinking tradeoffs](../results/2026-12-08-native-loading.md)

[Offloading research and project safety assessment](offloading-research.md)

- Measure prompt processing and decode separately.
- Record exact model, quant, flags, and backend version.
- Keep failed runs in the record if they explain later fixes.
- Prefer one changed variable at a time for tuning.

## Core metrics

For streaming comparisons, `benchmark.py ... stream` keeps prose, code and
explanation in separate summaries. Distinguish first output from first visible
content on reasoning models. Decode estimates use server-reported token counts;
do not infer token counts from characters or SSE event counts. A speculative event
can carry several tokens. Retain native engine timing and acceptance data when
available. Short-input decode, long-depth decode, aggregate concurrent throughput
and full-request wall time are different measurements.

Verify the effective backend before ranking results. An unavailable CUDA DLL can
cause llama.cpp to accept `-ngl all` while using CPU; explicit `--device CUDA0`
and device enumeration in the launch environment avoid this silent fallback.
Compare CPU and GPU results in separate tables. Also record actual model storage:
the December 8 model drive was a SATA Samsung 860 EVO, measured at about 0.55 GB/s
for unbuffered sequential QD1 reads, rather than the 7 GB/s NVMe example in the
offloading post. Filesystem and physical drive both affect cold-load comparisons.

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
- speculative decode: off for the baseline; test MTP separately and retain its
  acceptance counters, memory cost and independent quality results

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
