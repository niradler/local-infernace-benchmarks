# Offloading evaluation, 2026-12-08

**December9 update:** the installed Seppia daily vision128K profile now beats the matched local Ollama configuration on short prompts (about200-211 versus113-116tok/s), with the same8/9 thinking-enabled correctness screen, tools and image passing. Fast32K MTP medians are287-329tok/s throughStudio. [Current presets, caveats and raw evidence](../results/2026-12-09-daily-setups.md). Earlier measurements below remain historical.


## Recommendation

Keep the installed Studio/Strata profiles while testing candidates. Use the shared
quality and memory gates before accepting speed changes. The existing same-shard
study favors Strata for 256K text, while Studio remains the tested managed UI and
vision fallback. Those are recorded December 7 results, not a new qualification
of today's runtime. [Local comparison](../results/2026-12-07-qwen4-optimization/comparison.md)

The native loading ablation is complete: resident mmap did not improve the 16K
screen, and non-mmap resident loading crossed the commit floor even after WSL
reclaimed memory. Doubling microbatch then reduced fresh 256K latency from 109.99
to 80.02 seconds, with slower replay/decode and the same remaining reasoning error.
Keep diagnostic capacity/performance results separate from profile qualification.
The local study also observed only 2.4 GiB commit headroom despite 16.3 GiB available
physical RAM. Eager loading, OS page locking and CUDA pinned buffers are distinct
operations; weight-file size alone does not predict startup commit requirements.

## Tensward safety and compatibility check

Reviewed source revision **1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9**, whose package
metadata says **0.5.0**. Source was cloned for inspection without installation,
imports, build hooks or execution. Cached web pages described an older vLLM-only
version; the pinned source includes llama.cpp and Ollama import paths. This is a
bounded source review, not a full security audit, dependency vulnerability scan,
release-binary verification or independent reproduction of upstream speed claims.

| Check | Finding | Local decision |
| --- | --- | --- |
| License and packaging | Apache-2.0; Python >=3.11; httpx, packaging and Pydantic dependencies; custom Hatch build hook can bundle a Linux native census library | Pin source and a resolved dependency set if installing; review the optional native artifact separately |
| Process launching | Argument-list subprocesses in the inspected launch path; local model directory mounted read-only for Docker | Positive safeguards, but the engine still executes with the invoking user's access |
| Network and secrets | Measurement uses loopback and generated API-key plumbing; offline defaults suppress hub lookups and vLLM usage reporting, unless the caller overrides them | Explicitly verify effective environment, loopback binding and auth; do not assume isolation from the name of the tool |
| Environment | Native runtime starts from `os.environ` before applying its filters and engine settings | Use a dedicated minimal environment so unrelated credentials do not reach the engine |
| Serving | `served_argv` defaults its host argument to `0.0.0.0`; persistent serving has separate lifecycle and auth configuration | Do not export/start persistent serving as part of a tuning trial; explicitly bind loopback if later used |
| Windows | Package classifies Linux; native cleanup uses `os.killpg` and `/proc` readers | Do not run the native process manager against Windows Studio; evaluate in a separate WSL environment if selected |
| Memory | NVIDIA sampler queries used/total memory; host readers focus on Linux/macOS, not Windows commit charge | Keep this repo's direct free-counter and Windows host sampler as acceptance evidence |
| Quality | Useful answer/tool-call comparisons and one-change trials; upstream also supports quality-affecting choices | Run independent expected-answer checks; parity with an incorrect baseline is insufficient |

Sources at the inspected revision:
[README](https://github.com/Tensward/tensward/blob/1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9/README.md),
[package metadata](https://github.com/Tensward/tensward/blob/1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9/pyproject.toml),
[runtime](https://github.com/Tensward/tensward/blob/1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9/src/tensward/runtime.py),
[serving](https://github.com/Tensward/tensward/blob/1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9/src/tensward/serve.py),
[NVIDIA sampler](https://github.com/Tensward/tensward/blob/1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9/src/tensward/platforms/nvidia.py).

Verdict: **worth an isolated experiment, not qualified for automatic adoption**.
Its published L4/H100 improvements do not predict this RTX 4090's performance.
Ollama-to-llama.cpp results also change the engine and cannot isolate tuning alone.

The first native follow-up reached a host commit limit under concurrent WSL
activity. After diagnosing reclaim, the matched Qwen4 loading, microbatch and
thinking experiments and the full 256K performance comparison completed. A small
native Nomic GPU run also passed the shared harness and both memory floors.
[December 8 results and limits](../results/2026-12-08-native-loading.md).

## Relevant alternatives

These are documentation-level compatibility checks, not source or binary safety
clearances. No new runtime from this list was installed or executed in this review.

MFlashKV is conceptually relevant to sparse SSD reads such as Engram rows, but it
is a low-level accelerator-initiated block-I/O library. It does not itself provide
a llama.cpp/Studio integration, expert-residency policy or a model quality check.
Its documented target removes the selected controller from normal Linux block
access while active. Even read-only experiments would need dedicated offline
storage and supported accelerator/network hardware; WSL does not turn the Ada
4090 into the required Hopper-or-newer GPU. Track this work without applying its
controller-unbind or raw-write examples to the workstation.
[MFlashKV requirements and ownership](https://github.com/MiniMax-AI/MFlashKV#build),
[transport design](https://github.com/MiniMax-AI/MFlashKV/blob/main/DESIGN.md).

| Project | Fit for this workstation | Decision |
| --- | --- | --- |
| [llama.cpp llama-bench](https://github.com/ggml-org/llama.cpp/blob/master/tools/llama-bench/README.md) | Direct prefill/decode microbenchmarks alongside the already used server | Use to isolate runtime behavior, then confirm with real API prompts, quality and full context; synthetic throughput alone is insufficient |
| [Strata](https://github.com/Niko1221/Strata/blob/main/docs/HOW_IT_WORKS.md) | Existing local 4090 evidence; CPU expert execution, GPU expert caching and tiered KV | Keep current pinned installation; qualify updates independently. SSD lookup rows are different from streaming all experts from SSD |
| [Basalt](https://github.com/jesdga95/basalt) | Targets Blackwell sm_120 / GB10, whereas the 4090 is Ada | Track methodology and quality tests; do not install as a 4090 replacement |
| [KTransformers](https://github.com/kvcache-ai/ktransformers) | Relevant CPU/GPU heterogeneous inference research; current work centers on kt-kernel | Research candidate only until exact checkpoint, quant, Windows/WSL path, memory fit and installation source are qualified |
| [MiniMax MFlashKV](https://github.com/MiniMax-AI/MFlashKV) | Accelerator-driven 4 KiB NVMe block I/O, not a drop-in inference engine or KV-cache policy. CUDA requirements specify Linux x86-64, Hopper or newer, DOCA 3.4 and a supported RoCEv2 NIC | Research only on this Windows/Ada 4090 workstation. The SSD-side kernel module takes exclusive NVMe-controller ownership; raw writes can overwrite partition/filesystem metadata. No module, disk takeover or example executed |
| [vLLM benchmark skill](https://github.com/vllm-project/vllm-skills) | Official source; search showed 251 installs for `vllm-bench-serve` and GitHub showed 107 repository stars | Optional skill to install if choosing vLLM's streaming/concurrency benchmark. This is not a reason to replace the serving runtime or a security approval |

## Corrections to the offloading post

- Four-bit storage is about one quarter of 16-bit storage before scales, metadata
  and mixed precision. Model weights alone do not include KV, workspaces, staging
  buffers, OS page cache or desktop use. A total exceeding VRAM plus RAM does not
  imply that every engine will automatically make SSD offload usable.
- CPU choice and RAM bandwidth matter when offloaded experts execute on the CPU.
  Dense layers can also be split for CPU execution; offloading does not always
  mean copying every layer to the GPU for every token.
- CUDA pinned memory enables high-throughput DMA and asynchronous transfers.
  GPU-direct access requires mapped pinned memory or a separate mechanism. Pinning
  does not remove PCIe's bandwidth limit, and no universal 2x improvement follows.
  Excessive pinning can hurt the host. SSD direct I/O, OS caching and GPU storage
  paths are separate techniques with distinct support requirements.
- MoE hot-expert caching is workload-dependent. Cache hit rate, misses computed on
  CPU versus uploaded to GPU, transfer bytes and accepted speculative tokens are
  useful runtime instrumentation. They are not inferable from wall time alone.

[NVIDIA transfer, pinned memory and zero-copy guidance](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#data-transfer-between-host-and-device)

## Issue status and next measurements

- [#1](https://github.com/niradler/local-infernace-benchmarks/issues/1): pinned
  Tensward Dense27B baseline completed,16/16 requests; TTFT optimizer returned no offer. Qwen4 startup/commit failures and bounded follow-ups are retained; no kept profile is claimed.
- [#2](https://github.com/niradler/local-infernace-benchmarks/issues/2): shared
  `quality` workload added with the existing three fixtures, last complete JSON,
  raw outputs, expected/actual diffs and nonzero failure status. Coding and
  tool-call fixtures remain an extension; the screen is not general reasoning proof.
- [#3](https://github.com/niradler/local-infernace-benchmarks/issues/3): `strata`
  API target, direct-free VRAM floors and sampled Windows commit headroom added.
  Server parity flags still require explicit launch configuration. Actual
  Strata/native-timing qualification and cleanup are tracked in the December8 coverage ledger.

For the selected experiment: record binary and model hashes, effective settings,
hardware, storage path and initial cache state; run A/A repeats, then change one
flag. Use single-user short coding/decode, fresh 16K, fresh near-256K and exact
replay, followed by independent quality. Keep speculation off first. Select on
latency and correctness subject to observed VRAM/commit floors; verify the winner
after a fresh load. Measure streaming TTFT and inter-token p50/p95 separately
before claiming interactive responsiveness. Do not flush the OS cache, alter the
pagefile, evict models or replace persistent profiles as an incidental benchmark step.


## December8 expanded research and local qualification

The [measured method matrix](../results/2026-12-08-method-matrix.md) now includes
same-GGUF Seppia plain/MTP/DFlash2, CUDA-qualified quantization, direct pinned/pageable
transfer and read-only actual-disk results. The local300+tok/s claims are reproducible
on short requests, with important memory/quality limits; source headlines are not
substituted for local results. Seppia's BSL1.1 license differs from Apache/MIT.

KTransformers was checked again against current upstream source tree
`350fefb23894eeedb8e362b46a05edd4f421a9fc` and its open
[qwen4_exp integration request2179](https://github.com/kvcache-ai/ktransformers/issues/2179).
The recursive tree was complete and contained no named Qwen4/Qwen3.8 implementation.
This is compatibility-review evidence, not a successful local engine test.
Its [AVX2 tutorial](https://github.com/kvcache-ai/ktransformers/blob/350fefb23894eeedb8e362b46a05edd4f421a9fc/doc/en/kt-kernel/AVX2-Tutorial.md)
means the i7's lack of AMX/AVX512 is not by itself a universal exclusion: AVX2 is
supported for listed formats on Linux. However, no compatible pinned implementation
for this Qwen4 GGUF was established. No installer or remote model code was executed,
and no performance number is claimed. This remains an integration research item,
with the exact architecture/format requirement recorded instead of a fabricated
hardware benchmark.

For a reproducible Seppia text-only256K launch, use the pinned v0.6.3 executable
with these measured settings (substitute verified local paths):

```powershell
& $seppia serve $model --host 127.0.0.1 --port 8087 --model-id seppia-qwen4 `
  --api-key-file $keyFile --cors-origin off --vision off --drafter none `
  --quant kv=seal2 --embed-host on --ctx 262144 --vram-budget 21gb `
  --prefill-chunk 2048 --kv-disk off --kv-host-budget off --moe-host-mb off `
  --qcache-dir $ownedCache
```

Use the existing private key file, never a literal credential in argv or reports.
The native benchmark command arrays in raw profile JSON are authoritative. Plain
Seal2 passed full-depth memory gates with more margin than MTP; all still failed
one absolute reasoning field. DFlash+Seal2 failed quality parity and was rejected.
The public `stream` workload measures server-accounted output, first-output latency
and subsequent decode separately; `quality` and `retrieve` remain separate checks.
