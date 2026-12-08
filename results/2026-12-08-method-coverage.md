# Optimization method coverage and follow-up evidence

**December9 update:** the installed Seppia daily vision128K profile now beats the matched local Ollama configuration on short prompts (about200-211 versus113-116tok/s), with the same8/9 thinking-enabled correctness screen, tools and image passing. Fast32K MTP medians are287-329tok/s throughStudio. [Current presets, caveats and raw evidence](2026-12-09-daily-setups.md). Earlier measurements below remain historical.


This is the detailed coverage index for the resources and techniques discussed on
December 8. It complements the [completed native study](2026-12-08-native-loading.md).
Measured, investigated, unsupported and unfinished are separate statuses. Failed
quality or resource checks remain visible. No universal performance claim follows
from a representative fixture or an upstream author's benchmark.

## Coverage ledger

| Resource or technique | Existing evidence | Current follow-up |
| --- | --- | --- |
| Native llama.cpp microbatch 512/1024 | Matched 16K and full 256K; 27.2% lower fresh-256K latency, slower replay/decode | Complete on both builds: standalone27.2%, installed Studio24.5% lower fresh latency; replay/decode tradeoffs retained |
| mmap, resident mmap, non-mmap | Native loading ablation; resident mmap no benefit, non-mmap failed commit budget | Completed failure evidence; compare Linux behavior if Tensward offers it |
| Thinking off/on | Equal-budget fixtures improved 3/9 to 8/9; closing-stock inconsistency remains | Complete, no absolute quality pass claimed |
| Tensward | Pinned source/dependency review at 1c2f2d007c591f709e7cd54a6bce4c2216a0f4f9 | Dense27B baseline completed16/16 requests; no optimizer offer. Qwen4 GPU workload completed twice with8GiB limit; CPU calibration interrupted during wrap-up; no kept optimization |
| Installed Studio llama.cpp | Completed b13029 control/candidate plus twelve additional method screens | [Detailed matrix](2026-12-08-method-matrix.md); temporary idle policy restored and saved overrides unchanged |
| Strata | Previous same-checkpoint full-context and vision work | Actual refreshed PLE-direct/cache0 profile reached health then failed commit floor; historical results remain dated |
| Basalt | Documented Blackwell target; workstation is Ada RTX 4090 | Actual CMake SM89 attempt failed the explicit SM120/121 guard; incompatible GPU exclusion, source pinned and MIT verified |
| MFlashKV | Documented Hopper+/RoCE/DOCA/Linux requirements and exclusive NVMe ownership | Pinned MIT source and actual Ada/no-InfiniBand hardware checked: excluded; no raw disk/controller takeover performed |
| Quantization | Shared model identity held constant for causal runtime comparisons | Complete CPU fallback plus positively qualified CUDA F16/Q8/Q4 runs; semantic4/4, Q4 vector deviation retained |
| Pinned versus pageable memory and transfer overlap | Prior pinned-copy/GEMM overlap fixture | Complete:17.86 vs23.92GB/s,1.339x; bit-exact copy/GEMM overlap3.6-16.0% wall reduction, not an LLM claim |
| Static CPU expert placement | Earlier Qwen4 2/4-layer and 6-layer screens | Complete:8/12 CPU-expert-layer screens, resource telemetry and8/9 quality retained |
| GPU hot-expert cache / CPU misses | Earlier cache-size and CPU-share experiments | Complete cache0/256/512 and CPU-miss-share screens; measured combined profiles separated from policy mechanism claims |
| KV precision, batching, Flash Attention, MTP | Earlier 16K matrix and independently graded regressions | Complete twelve-profile installed screen; Flash-off/F16 failed commit floor; MTP did not win this16K workload |
| Prefix reuse | Exact native replay accounting and full 256K trials | Keep fresh and replay metrics separate in every engine comparison |
| Seppia / 300+ tokens/s claims | Local plain, MTP and DFlash2 short streams; 580 tok/s median coding with DFlash2 | Seal2 full qualification complete3pairs/profile. DFlash+Seal2 lost correct allocation fields:5/9 vs8/9; reject as default |
| NInfer RTX 4090 | Pinned source, official portable CUDA 12.9 release and official tokenizer/config verified | Exact-release conversion/attachment verified;64K MTP/DFlash initializations failed VRAM floor. Plain CLI failure retained; no local NInfer throughput claim |
| Resource lifecycle | Host/guest/container diagnosis, memory floors, owned PID/port cleanup | Required before/after evidence for each new run |

## Environment and safety work

The existing Ubuntu runtime was llama.cpp build 4888, with CUDA compiler 11.5;
it is not a valid reference for the current Qwen checkpoints. Official b13077
Linux CUDA 12.8 archives were downloaded from ggml-org releases and verified
against GitHub's published SHA-256 digests before execution. Their GLIBC_2.38 and
GLIBCXX_3.4.32 requirements exceed this Ubuntu 22.04 environment. The isolated
container path uses a pinned Ubuntu 24.04 base and the verified archives instead
of modifying the distro's system C library.

Tensward's locked dependency downloads timed out in WSL. The same exact wheel URLs
were reachable from Windows. Runtime wheels were mirrored through that working
path, verified against `uv.lock` hashes, and installed offline into a dedicated
WSL Python 3.12 environment. This preserved the dependency versions rather than
loosening requirements to make installation pass. No global Python environment
or existing inference runtime was replaced.

## Installed Studio qualification

Build b13029 completed a matched text-only 256K study: microbatch 512 fresh median
84.806 s versus 1024 median 63.988 s, a 24.5% reduction. Prefill rose from 3,119 to
4,154 tokens/s; decode fell from 77.63 to 73.14 tokens/s; replay increased from
0.973 to 1.036 s. At 16K, fresh latency fell from 6.777 to 6.029 s; replay increased
from 2.575 to 2.881 s. All exact-token, no-truncation and needle checks passed.
Quality remains imperfect; raw per-field answers are preserved. Evidence:
`results/raw/studio-methods-20261208-180839`. Both child processes unloaded and
ports closed; original idle policy restored exactly and persistent overrides
unchanged. Cache/CPU/KV/Flash Attention/MTP screens completed separately in studio-methods-20261208-181835.

The first attempt (`studio-methods-20261208-175910`) was interrupted by the
120-second Studio idle-unload policy because direct native-child benchmark traffic
bypasses Studio request accounting. Repeating with a temporary idle exemption
completed; the original policy was restored in `finally`. Initial pressure evidence
is retained rather than discarded.

Tensward environment preparation found certifi 2026.7.22 affected by
GHSA-6q48-6c7w-9gw2. Only the isolated environment was patched to 2026.10.19 with a
verified wheel; dependency checks passed and the final OSV query returned no known
advisories for the 13 runtime packages. This is dependency screening, not a
guarantee of safety.

This document will be updated with measured results, artifact paths, failures,
compatibility evidence and final cleanup status as each item completes.

## Published 300+ tokens/s claims

Nir requested a direct check of published generation speeds on December 8. The
[378 tokens/s Qwen4 report](https://www.reddit.com/r/LocalLLaMA/comments/1yetb3n/running_qwen435ba3b_udiq4_xs_on_a_single_rtx_4090/)
uses NInfer, GPU-resident experts, a RAM-resident Engram table and a separate
DFlash2 drafter. Its author distinguishes cold loading from cached generation.
These are author-reported results, not reproduced workstation measurements.
They merit testing rather than dismissal.

[Seppia](https://github.com/sfumato-ai/seppia) publishes RTX 4090 same-GGUF
plain, native-MTP and DFlash2 measurements and offers native Windows SM89 binaries.
Pinned source inspected: `d42194aed7479cf794520764b5d1d5e0fd26c704`.
Portable v0.6.3 CUDA 12.8 archive SHA-256:
`4d8126aa93b9bdf9a558f121a70694779f16b4fd78dc5e937f8f5117ef03b36f`.
The archive passed verification and its help command ran. No installer or global
runtime replacement was used. Source review covered API key-file handling,
loopback binding, cache destinations and local model loading. This limited review
and a matching publisher digest do not establish that a binary is free of defects.
Seppia uses BSL 1.1; local research testing does not establish unrestricted
commercial deployment rights.

The [RadixArk DFlash2 checkpoint](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)
is Apache-2.0, a 395M-parameter BF16 Safetensors drafter. Only JSON, Safetensors,
license and documentation were fetched; no remote model code was executed.
Pinned revision: `162f0a55c9d0649a91eaf7d4514df15f6c5c95c8`; weights SHA-256:
`50dd263ecee4e8e8ec26c1a7c3d3b9630450305483c35cad2f4b60cb7ad3dc9d`.
All fetched artifacts passed their repository digest/size checks.

Local qualification compared concurrency-one prose, code and explanation
streams with a 512-token output cap, deterministic sampling and thinking disabled.
Report time to first output, server-reported token counts, subsequent decode rate,
and total wall time separately. Also run the independent quality fixtures and full
API retrieval. A configured 256K capacity with a short input is not a 256K-depth
decode measurement. Drafting speed depends on accepted proposals and workload;
token-rate headlines alone cannot establish answer quality.

NInfer latest source was initially inspected at
`a6fda8b0153ee1c16fae35b676bcb5065692f9ba`; the actual conversion used the matching
release commit documented below. Local initialization failures are retained;
no reproduced NInfer throughput is claimed.

### First local Seppia results

With the same existing Qwen4 GGUF, short coding requests measured a median
227.23 tokens/s plain, 336.51 with native MTP, and 580.25 with DFlash2. Each uses
three distinct-prefix trials, 512 server-reported output tokens, concurrency one,
temperature zero, seed 2741 and thinking disabled. Client SSE estimates exclude
time to first output; native timing logs independently show the same order of
magnitude (512 generated tokens in about 0.88 s for the first DFlash2 coding run).
These are throughput fixtures with capped output, not executable coding tests.
Prose and explanation rates are lower and remain separate in the raw evidence.

All three profiles scored 6/9 reasoning fields with thinking off and 8/9 with
thinking on at a separate 4,096-token output budget. The stock-closing error
remains; no absolute quality pass is claimed. Full retrieval found all three
markers at 260,839 input tokens in approximately 18.1â€“18.3 seconds, but minimum
free VRAM fell below the 1,536 MiB desktop floor. Those full-context profiles
failed qualification despite retrieving correctly. Every owned process exited
and port 8087 closed; host commit recovered above 40 GiB after unloading.

Evidence: `results/raw/seppia-20261208-183442`. Requested `kv=int8` resolved to
FP8 in this engine's live banner and performance log; report the effective format.
The initial default-policy attempt (`seppia-20261208-183208`) also failed the
4,096 MiB commit floor. Source inspection identified automatic elastic MoE host
backing and automatic host-KV parking. The retest explicitly disabled both with
`--moe-host-mb off --kv-host-budget off`; host memory then passed. Disk parking was
disabled, all routed experts stayed on GPU, and the Engram table stayed on host.
Seal2 KV completed separately, recovering resource headroom but showing a DFlash quality regression, as documented in the matrix.


## Completed supporting studies

The [matrix](2026-12-08-method-matrix.md) includes the installed Studio screen,
Seppia drafting/KV study, matched short-stream fixtures, qualified CPU/CUDA
quantization, pinned transfer/overlap, actual SATA storage and the separate
uncensored-model setup. The managed Studio twelve-profile screen and all four
short-stream profiles restored persistent settings and closed owned ports.

Basalt source `434428f1bd7202bcb7f43b036b131630b5a59976` (MIT) was actually tested
with an SM89 CMake configuration; its SM120/121 main-generator hardware guard
rejected the workstation. Ada peer-expert support does not make Ada a supported
main generator. Evidence: `results/raw/compatibility-20261208/basalt-sm89.txt`.
MFlashKV source `d9abc9d4d152347b2ddcc4bfca6352596f69c326` (MIT) requires Linux,
Hopper+, DOCA3.4/RoCEv2 and exclusive NVMe ownership. The actual Ada GPU and absent
InfiniBand device were checked. Its disk/kernel examples were excluded without
raw writes or controller takeover; this is not an inference benchmark result.

The G: model disk is a SATA Samsung860EVO1TB. Read-only cache-bypassing samples
measured0.548GB/s sequential,0.0325GB/s random4KiB and0.303GB/s random128KiB atQD1.
Linux ext4 staging of the two original Qwen shards verified both SHA-256 hashes;
a Qwen4 Tensward startup reached readiness in10s there versus timeout above180s
through G:DrvFS. This is an observed path/startup difference, not a controlled
inference-throughput comparison. Private staging caches remain for reproducibility;
owned files received targeted cache-release advice, without global cache flushing.

## Tensward completed Dense27B experiment

Pinned Tensward0.5.0 ran inside an isolated local Ubuntu24.04 container with the
verified llama.cpp b13077 binary, network disabled, read-only model mount, UID1000,
14GiB memory limit and no anonymous swap. The engine was Tensward's local child
inside the same container so its native metric collection remained valid.
Sixteen of sixteen requests completed on Qwen3.8-27B Q4_K_M: output43.9tok/s,
total351.7tok/s,0.31req/s, TTFTp954277ms and TPOTp9522.1ms. Those are different
metrics: total tokens/s includes input and is not generation speed. The one mock
add-tool call parsed correctly; one tool request does not establish tool quality.
The suite was a12-record synthetic mixed workload at16K context and256 output cap.

The optimizer returned `offer:null` / `NothingToTry` for the TTFT goal. Repeated
no-offer calls were not separate optimization experiments; no optimized winner
was produced. Evidence: `results/raw/tensward-20261208-190442`, including copied
project artifacts. All owned containers stopped. Multiple Qwen4 trials failed
host commit or startup limits; failed runs remain in raw evidence. No floor was
lowered and no successful Qwen4 Tensward optimization is claimed.

## Uncensored alternative

AtomicChat AD-IQ4_XS is installed as `qwen4-uncensored`, with full256K, tools and
vision verified. See [the setup guide](../docs/unsloth-studio-qwen4.md#verified-uncensored-alternative-december-8).
The highest-likes compatible uncensored GGUF selection was a popularity choice,
not a measured quality ranking. It is kept separate from base-checkpoint ablations.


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


## Current Strata refresh outcome

The saved profile was preserved byte-for-byte. A separate owned text-only profile
used PLE direct file reads and disabled the3GiB conversation cache. The engine
became healthy but still failed Windows commit headroom before performance trials:
minimum150MiB, despite1,720MiB freeVRAM. Logs identify the16.25GiB pinned expert
arena plus automatic GPU cache as the remaining host-commit burden. PLE direct
alone does not fix that. All owned processes stopped, port8891closed, original
config hash unchanged, and commit recovered above36GiB. No successful refreshed
throughput is claimed. Evidence: results/raw/strata-refresh-20261208-200729.

A smaller explicit expert cache remains unqualified; the older dated Strata
measurements remain historical evidence, not proof this current automatic profile
fits every desktop state. This failure is preserved rather than hidden by lowering
the memory floor or changing the pagefile.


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
