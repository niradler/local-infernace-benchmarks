# Installed Studio optimization matrix — December 8, 2026

**December9 update:** the installed Seppia daily vision128K profile now beats the matched local Ollama configuration on short prompts (about200-211 versus113-116tok/s), with the same8/9 thinking-enabled correctness screen, tools and image passing. Fast32K MTP medians are287-329tok/s throughStudio. [Current presets, caveats and raw evidence](2026-12-09-daily-setups.md). Earlier measurements below remain historical.


RTX 4090 24 GB; Qwen4-35B-A3B UD-IQ4_XS, both existing shards; managed llama.cpp b13029. Text only, one 262,144-token slot. Baseline batch/microbatch 1024/512, Q4 K/V, fit target 4,352 MiB, lazy mmap, 256 MiB expert cache, no speculation. Quality: temperature zero, seed 2741, thinking enabled, 4,096-token budget per case. The three fixtures contain nine independently graded fields.

Fresh and replay performance uses three pairs per profile, exactly 16,384 input and 256 generated tokens, plus a midpoint needle. The control/microbatch finalists additionally use three full pairs of 261,632 input and 64 generated tokens. The failed initial idle-timeout study is excluded from this table and retained separately. These are workstation measurements with ordinary desktop background activity, not isolated laboratory runs.

## 16K screen

| Profile | Status | Fresh median s | Replay median s | Prefill tok/s | Decode tok/s | Quality fields | Lost correct fields | Changed wrong answers | Min free VRAM MiB | Min commit MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| control-512 | measured | 6.777 | 2.575 | 3848.090 | 101.789 | 8/9 | 0 | 0 | 3091.000 | 9377.727 |
| microbatch-1024 | measured | 6.029 | 2.881 | 5147.470 | 89.852 | 8/9 | 0 | 0 | 3039.000 | 10068.707 |
| cache-off | measured | 8.177 | 2.570 | 2908.281 | 101.750 | 8/9 | 0 | 0 | 3140.000 | 19462.285 |
| cache-512 | measured | 6.548 | 2.516 | 4017.000 | 104.417 | 8/9 | 0 | 0 | 3146.000 | 15749.449 |
| cpu-misses-half | measured | 9.101 | 2.957 | 2675.673 | 86.188 | 8/9 | 0 | 0 | 3109.000 | 19111.684 |
| cpu-misses-all | measured | 8.585 | 2.623 | 2709.879 | 97.787 | 8/9 | 0 | 0 | 3147.000 | 18704.129 |
| cpu-experts-8 | measured | 6.331 | 2.435 | 4147.673 | 107.165 | 8/9 | 0 | 0 | 3239.000 | 15566.402 |
| cpu-experts-12 | measured | 7.892 | 2.902 | 3261.675 | 89.320 | 8/9 | 0 | 0 | 4887.000 | 15402.938 |
| batch-2048 | measured | 6.737 | 2.531 | 3868.265 | 103.312 | 8/9 | 0 | 0 | 3160.000 | 15790.828 |
| kv-q8 | measured | 8.917 | 3.186 | 2838.601 | 81.858 | 8/9 | 0 | 0 | 3241.000 | 14332.707 |
| kv-f16 | measured | 11.384 | 3.703 | 2122.779 | 70.297 | 8/9 | 0 | 0 | 3282.000 | 11407.633 |
| f16-no-flash | failed | — | — | — | — | 2/2 | — | — | 3357.000 | 3721.629 |
| mtp-2 | measured | 9.182 | 2.884 | 2583.033 | 90.833 | 8/9 | 0 | 0 | 3099.000 | 12820.516 |
| mtp-4 | measured | 10.306 | 3.819 | 2573.232 | 67.374 | 8/9 | 0 | 0 | 3144.000 | 11992.746 |

Resource minima cover the whole profile including loading and quality; performance medians cover only the named workload. A profile can finish measuring while failing absolute quality. Lost correct fields and changed wrong answers compare the thinking-on control, not an absolute oracle pass. Partial failed-quality fixtures are shown as partial counts, never as nine completed fields.

## Full 256K finalists

| Profile | Fresh median (range) s | Prefill tok/s | Decode tok/s | Replay median s |
| --- | ---: | ---: | ---: | ---: |
| control-512 | 84.806 (84.233–85.867) | 3119.10 | 77.63 | 0.973 |
| microbatch-1024 | 63.988 (63.705–64.092) | 4153.67 | 73.14 | 1.036 |

Microbatch 1024 reduced fresh full-context wall time by 24.5%, while reducing decode throughput and increasing replay latency. It is a prefill-oriented candidate rather than an across-the-board win. No persistent daily profile was changed.

## What changed, failures, and cleanup

CPU-experts-8/12 are placement profiles: manual layer placement plus CPU per-layer embeddings and the named number of CPU expert layers. Their results describe the combined placement, not a pure hardware-independent CPU-offload effect. KV format changes can also change automatic fitting. CPU-miss share is a policy setting for cache misses, not proof that every expert request hit a particular execution path.

- **f16-no-flash failed:** Measurement or resource gate failed. Sampled Windows commit headroom crossed the requested floor

The Flash Attention off/F16 profile crossed the 4,096 MiB Windows commit-headroom floor. It is not a successful speed result, and the floor was not lowered to force completion. Native-child traffic bypassed Studio's 120-second idle timer in the initial attempt. The completed studies temporarily disabled that timer and restored the exact original policy in finally.

- `results/raw/studio-methods-20261208-180839`: idle policy restored **True**; persistent override hash unchanged **True**; every owned child port closed and Studio idle **True**.
- `results/raw/studio-methods-20261208-181835`: idle policy restored **True**; persistent override hash unchanged **True**; every owned child port closed and Studio idle **True**.

Raw JSON includes requested/effective settings, individual timings, full responses, per-field diffs and before/after host/GPU counters. See the [coverage index](2026-12-08-method-coverage.md) for other engines, transfer and quantization fixtures and compatibility exclusions.

## Same-GGUF Seppia engine and drafting

Portable Seppia v0.6.3 CUDA 12.8, native Windows SM89, same source GGUFs. Effective dense precision is INT8; expert formats are IQ4_XS/Q4_K. This is a different inference implementation and precision policy, not proof of bit-identical computation. Engram stays on host and routed experts on GPU. Explicitly disable automatic expert host backing, host-KV parking and disk-KV parking. API auth rejects anonymous and wrong-key requests. Sources and archive/checkpoint hashes are in the coverage index.

Short streams contain 54–71 model-reported prompt tokens and exactly 512 output tokens, three trials for each prose/code/explanation prompt, concurrency one, thinking off, temperature zero and seed 2741. SSE decode estimates exclude the first output; native logs corroborate the rates. Code output is capped and is not an executable coding pass. Full retrieval uses 11,800 records, 260,839 input tokens and 30 output tokens; it is different from Studio's forced 261,632/64 native workload. No percentage comparison between these two different workloads is claimed.

| Profile / effective KV | Prose tok/s | Code tok/s | Explanation tok/s | Quality off / on (of 9) | Fresh full s (n) | Replay full s (n) | Min free VRAM MiB | Min commit MiB | Capacity/resource status |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- |
| plain-FP8 | 227.03 | 227.23 | 227.71 | 6 / 8 | 18.093 (1) | — | 560 | 17956 | failed |
| mtp-FP8 | 295.27 | 336.51 | 321.81 | 6 / 8 | 18.249 (1) | — | 129 | 16508 | failed |
| dflash2-FP8 | 353.43 | 580.25 | 360.76 | 6 / 8 | 18.227 (1) | — | 131 | 16991 | failed |
| plain-seal2 | 222.10 | 221.98 | 221.78 | 3 / 8 | 20.327 (3) | 0.181 (3) | 2609 | 19056 | complete |
| mtp-seal2 | 295.71 | 342.02 | 309.21 | 6 / 8 | 20.477 (3) | 0.226 (3) | 1576 | 18125 | complete |
| dflash2-seal2 | 365.64 | 568.05 | 364.33 | 6 / 5 | 20.496 (3) | 0.109 (3) | 1790 | 18267 | complete |

The requested `kv=int8` alias resolved to FP8 in this release; the live banner and native performance log are authoritative. The FP8 profiles retrieved correctly but failed the 1,536 MiB free-VRAM gate and stopped after the first full request. They are not valid full-context desktop candidates. Seal2 completed all three fresh/replay pairs for all three profiles. Plain Seal2 retains 2,609 MiB minimum free VRAM; native MTP has only 40 MiB above the chosen floor, so passing once is not a comfortable everyday margin.

**Reject DFlash2 + Seal2 as a default:** thinking-on allocation changed from the correct B,C,F / cost12 / value32 to infeasible D,F / cost11 / value33, reducing the field score from 8/9 to 5/9. All profiles still fail the absolute stock-closing oracle. Thinking-off ties can hide other changed wrong values. Plain FP8 stock closing222 and plain Seal2 closing174 are both wrong; MTP/DFlash2 Seal2 closing197 is also wrong. These remain in raw per-field evidence.

The first plain FP8 coding stream was an outlier (71.23 tok/s and 12.02 s TTFT), while subsequent coding streams were 228.91 and 227.23 tok/s. It is retained in the median and raw sample set. No clocks or power limits were changed. The CUDA 12.8 build reports L2 hints disabled; published CUDA 13.4 peak results are not assumed to apply.

Every completed Seppia profile recorded an exited owned process, closed port8087 and recovered host/GPU resources. The initial automatic-memory attempt in seppia-20261208-183208 failed the host commit floor and was preserved. The retest's explicit memory policy recovered host headroom; it did not lower a safety gate.

## Quantization fixture and transfer mechanics

Nomic Embed Text v1 was quantized locally from the verified F16 source with the installed b13029 quantizer. These small-fixture results are not a Qwen weight-quantization benchmark or a framework ranking. The first pass silently used CPU because the managed binary could not discover CUDA backend DLLs. A positive device-list probe identified the cause. The repeat prepended the existing Torch library directory and explicitly selected CUDA0; device listing, server logs and increased VRAM established CUDA execution. CPU and CUDA results are separate below. Source/target hashes, samples and rankings are retained in results/raw/quantization-20261208-185139 and results/raw/quantization-20261208-192430.

| Nomic format | File bytes | First batch inputs/s | Later five median inputs/s | Semantic top1 | Minimum cosine to F16 |
| --- | ---: | ---: | ---: | --- | ---: |
| **CPU fallback** | | | | | |
| F16 | 274290656 | 117.67 | 113.64 | 4/4 | 1.000000 |
| Q8_0 | 146146528 | 115.39 | 134.96 | 4/4 | 0.998367 |
| Q4_K_M | 90233024 | 155.72 | 171.31 | 4/4 | 0.949695 |
| **CUDA qualified** | | | | | |
| F16 | 274290656 | 304.16 | 491.15 | 4/4 | 1.000000 |
| Q8_0 | 146146528 | 312.61 | 452.27 | 4/4 | 0.998339 |
| Q4_K_M | 90233024 | 288.17 | 660.47 | 4/4 | 0.955119 |

On CUDA, Q8 was 7.9% slower than F16 while Q4 was 34.5% faster; a smaller file does not guarantee lower latency. All embeddings had768 dimensions and the shared semantic sanity ordering passed. Four top1 examples are a small smoke test; Q4's vector deviation remains measurable despite identical top1 answers. Quantized files are about53.3% (Q8) and32.9% (Q4) of F16 size, including metadata and unquantized tensors; real files are not exactly the nominal bit-width ratio.

The CUDA PyTorch transfer fixture alternated pageable/pinned order for12 samples, each eight128MiB host-to-device copies. CPU and GPU values matched exactly. Median bandwidth was17.857GB/s pageable and23.919GB/s pinned:1.339x, rather than assuming a2x benefit. This is a copy measurement, not an LLM throughput gain.

| Copy/GEMM token rows | Serial median ms | Double-buffered median ms | Wall-time reduction |
| --- | ---: | ---: | ---: |
| 1 | 5.223 | 4.639 | 11.2% |
| 64 | 4.868 | 4.692 | 3.6% |
| 512 | 5.110 | 4.292 | 16.0% |

Each pipeline uploads twelve2048x2048F16 weight blocks (96MiB total), uses two reusable GPU buffers and checks serial/overlapped outputs bit for bit. Twelve samples alternate schedule order. The biggest measured pipeline reduction was16.0% at512 activation rows; these mechanics do not prove any specific inference engine already implements or benefits from that schedule. The process exited after writing results/raw/transfer-20261208.json.

## Matched short streams on managed llama.cpp

Same public prose/code/explanation prompts as Seppia, 512 output tokens, three trials each, thinking off and concurrency one. Managed profiles here allocate16K context, while Seppia allocates256K; treat this as a practical configuration comparison rather than a controlled engine-only ablation. Time to first output is separate from subsequent decode. Prompt lengths were54-71 tokens.

| Profile | Prose tok/s | Code tok/s | Explanation tok/s | Median TTFT s |
| --- | ---: | ---: | ---: | ---: |
| control-512 | 131.11 | 132.22 | 130.42 | 0.135 |
| microbatch-1024 | 137.49 | 135.63 | 135.89 | 0.130 |
| mtp-2 | 129.55 | 157.35 | 141.18 | 0.158 |
| mtp-4 | 106.58 | 133.42 | 108.74 | 0.175 |

All four profiles completed nine streams; persistent overrides were unchanged, the idle policy was restored, and owned model ports closed. This throughput fixture does not grade the generated code as executable.

## Actual model-drive storage

The G: model drive is a Samsung SSD860EVO1TB SATA SSD. It is not a7GB/s NVMe device. A read-only unbuffered Win32 fixture bypassed the OS file cache without flushing shared caches or writing to the model/device. Three samples per workload, queue depth one:

| Workload | Median GB/s | Median IOPS |
| --- | ---: | ---: |
| sequential-4MiB-QD1 | 0.5476 | 131 |
| random-4KiB-QD1 | 0.0325 | 7924 |
| random-128KiB-QD1 | 0.3031 | 2313 |

These results include Python/Win32 overhead and do not measure the disk's maximum queue-depth performance. They explain why a generic NVMe offload expectation is unsuitable for this workstation. Raw evidence: results/raw/storage-readonly-20261208.json.

## Uncensored Qwen4 setup

The separately downloaded AtomicChat AD-IQ4_XS checkpoint is installed and qualified as Studio alias `qwen4-uncensored`. Three full-context fresh/replay pairs passed accounting, retrieval and resource checks; fresh median107.684s and replay1.134s. Thinking-on reasoning remains8/9. A fresh alias load also passed two mock tool calls and image number/shape extraction. Full settings, hashes and the alias-loading pitfall are in [the Studio setup guide](../docs/unsloth-studio-qwen4.md#verified-uncensored-alternative-december-8). This different checkpoint is not used for the causal base-model optimization table.


## NInfer exact-release qualification outcome

Official RTX4090 v0.1.20 CUDA12.9 portable archive was digest-verified (SHA256
91adf6916cb2f3fe0cd34950163383afdfdffc8249cbe212de74096071d71d7c).
The converter was pinned to its matching release commit
b0a2ab3382ea05e1d708ef536841f5eca10c274f. CPU conversion preserved the existing
GGUF sources; official attach_dflash2 separately appended the verified RadixArk
Safetensors drafter asQ8. The32,804,924,672-byte artifact passed all source/output
object checks, including81 drafter objects; finalSHA256
05ddbaf227a8610a3a2441c082c31ab742fe390515efd4843bd7be9d5a344329.
No global runtime, kernel or disk-controller module was installed.

The64K-context/2048-prefill GPU-expert profiles failed qualification:

| Profile | Outcome | Minimum free VRAM MiB | Minimum Windows commit MiB |
| --- | --- | ---: | ---: |
| plain-ram | CLI rejected draft-only option with speculation off | 21890 | 36723 |
| mtp-ram | Sampled free VRAM crossed the requested floor | 208 | 4150 |
| dflash2-ram | Sampled free VRAM crossed the requested floor | 481 | 4656 |
| dflash2-disk-direct | Sampled free VRAM crossed the requested floor | 420 | 14452 |

The original plain launch exited immediately; the generic readiness error is not
an actual180-second startup measurement. Removing draft-only flags fixes that
configuration error in the helper, but a successful plain measurement is not
claimed. MTP and both DFlash profiles crossed the1,536MiB free-VRAM floor during
initialization. Disk-direct Engram reduced host commit pressure relative toRAM,
but did not solve device capacity for this configuration. No tokens/s result is
reported. All four owned processes exited and port8088 closed. Further smaller
context/chunk or bounded hybrid-expert configurations remain unqualified. This
does not disprove upstream378tok/s: Seppia already demonstrated that the broad
300+tok/s class is achievable here. Evidence: results/raw/ninfer-20261208-195745.


## Strata refresh qualification failure

The separate PLE-direct/conversation-cache0 text profile reached health but failed
host commit before timing trials:150MiB minimum headroom,1,720MiB freeVRAM.
Logs still show a16.25GiB pinned expert arena plus automatic GPU cache. Direct PLE
alone did not solve combined host commit. The owned runtime stopped,8891closed,
and the saved launch config hash was unchanged. Smaller explicit expert-cache
profiles remain unqualified. See results/raw/strata-refresh-20261208-200729;
older Strata timing tables remain dated historical evidence.


## Final bounded Tensward Qwen4 run

The ext4-staged8GiB/no-swap container completed two GPU workload windows:
16/16 successes with automatic placement and16/16 with the frozen placement
(42 GPU layers, one CPU expert layer,16K context). Startup was9s and7s.
Generation throughput over the entire request window was104.93tok/s
(2,399 output tokens/22.863s) and101.01tok/s (2,430/24.058s), respectively.
These are complete-window output rates, not post-first-token SSE rates or a
manual-tuning speedup. The one mock add-tool parse passed. Independent9-field
quality parity was not established by this mixed-workload run.

This resolved the GPU-pass resource failure: minimum3,067MiB freeVRAM and
7,507MiB Windows commit headroom across the bounded attempt. The following
all-CPU calibration launched with `--n-gpu-layers0 --ctx-size2048`; it kept the
32GB model under the same8GiB cgroup, used about5.6GiB resident memory and roughly
12 CPU cores, and did not reach request progress after several minutes. It was
stopped as part of the requested wrap-up after353s total. The overall command
exited130 and is not a completed optimizer analysis. All owned containers and
engine children stopped; completed windows and interrupted-calibration evidence
were copied to results/raw/tensward-20261208-200824.

**Tensward conclusion:** useful workload/engine diagnostics were observed, but no
kept optimization or advantage over the manual tuning was demonstrated. It is not
recommended as a performance winner and should be omitted from the blog's main
story under Nir's editorial direction. This bounded interruption must not be
reported as a successful full optimizer run.


## Final validation and lifecycle

38 unit/integration tests, Python compilation, Ruff lint, formatting for all12
changed Python files, local documentation links and `git diff --check` passed.
A broad formatting scan flagged three untouched older benchmark wrappers; they
were preserved. No quality failure was suppressed to obtain these passes.
Studio is idle with no loaded models, its120s idle policy restored, native ports
8087/8088/8891closed, and no benchmark containers running. Targeted cache advice
on only the two owned ext4 copies reduced guest cache from8,434,012KiB to631,912KiB;
no pinned pages remained. Windows commit headroom subsequently recovered to
32,198MiB and VM working set fell from13.34GiB to5.35GiB, with further asynchronous
reclaim possible. This is not a promise of immediate zero VM allocation.
No shared cache flush, WSL shutdown, file deletion, global Docker prune, Git push
or publication occurred. Final snapshots and validation evidence are under
results/raw/resource-final-after-reclaim-20261208.json and
results/raw/final-validation-20261208.json.


## SATA to NVMe follow-up

A matched read-only test on the same verified Qwen4 GGUF measured sequential5.573GB/s onC: versus0.548GB/s onG: (~10.2x), random4KiB~2.4x and random128KiB~3.8x. This is disk access improvement; application gains are pending. The full library migration and runtime path checks are documented in [the NVMe report](2026-12-08-nvme-migration.md). Earlier inference timings remain results from their original storage paths.
