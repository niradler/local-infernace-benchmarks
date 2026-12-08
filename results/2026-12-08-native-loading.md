# Native loading checks, December 8

**Outcome:** increasing native Qwen4 microbatch from 512 to 1024 reduced fresh
256K latency **27.2%**, from **109.99 to 80.02 seconds** across three runs per side.
Capacity, retrieval and memory checks passed. Replay/decode were slower, and both
profiles retained the same reasoning error at 8/9 fields with thinking on. The
candidate is measured but not an absolute quality pass; no daily profile was
silently replaced. All benchmark-owned processes and listeners were cleaned up.

## WSL diagnosis and recovered memory

Ubuntu was stopped; Docker Desktop was the only running distribution. The Windows
WSL footprint declined from 10.03 GiB private / 8.56 GiB working set to 4.64 / 4.05
GiB during read-only checks, without shutting down WSL. A guest snapshot showed
roughly 45 GiB available, around 247 MiB cached file data and no swap in use.
BuildKit's cgroup then held about 574 MiB total (approximately 304 MiB anonymous
and 207 MiB file memory), later dropping to 338 MiB in Docker's display. A Windows
VM working set is not the sum of live container allocations.

The existing configuration caps WSL at 48 GB; that is not a fixed reservation.
`autoMemoryReclaim=gradual` was already enabled. The configured 30-minute distro
idle timeout is separate from reclaiming free/cached VM memory, and Docker services
can keep the distribution running. The observations do not support a constant
13 GiB application allocation or establish a leak. No reclaim setting was changed.
[Microsoft configuration reference](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)

## Successful Qwen4 retry and microbatch ablation

After host commit/physical headroom recovered to 38184/40396 MiB, the baseline and
resident-mmap configurations loaded and completed three exact fresh/replay pairs
each. All rows below used 16384 input tokens and 256 generated tokens in a 262144
slot, the same UD-IQ4_XS checkpoint, Q4 KV, 1024 logical batch, 4352 MiB fit target,
256 MiB expert cache and speculation off.

| Configuration | Load seconds | Fresh median seconds | Prefill tok/s | Decode tok/s | Replay median seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lazy mmap, microbatch 512, first baseline | 8.72 | 9.112 | 2815 | 77.60 | 3.356 |
| Resident mmap, microbatch 512 | 9.25 | 9.342 | 2749 | 76.06 | 3.330 |
| Lazy mmap, microbatch 1024 | 18.81 | 8.034 | 3862 | 68.01 | 3.803 |
| Lazy mmap, microbatch 512, final control | 8.68 | 9.349 | 2749 | 76.03 | 3.369 |

Microbatch 1024 improved fresh wall time 11.8% against the first baseline and 14.1%
against the final control. Its 8.005–8.044 s range did not overlap either baseline
range (9.092–9.225 s and 9.269–9.459 s). Prefill rose 37–40%, while decode fell
11–12% and exact replay became about 13% slower. Load time was also higher. These
are three-trial screening results, not a general performance guarantee. Auto-fit
can change placement when workspace size changes; the row measures the combined
working profile, not an isolated kernel effect.

Every tested reasoning-off profile passed only 3/9 fields: the dependency schedule
was correct, allocation was suboptimal, and stock reconciliation was wrong. Both
512 baselines chose A+D, value 30; microbatch 1024 chose A+C+E, value 27, whereas the
optimum is B+C+F, value 32. The tied score masks changed wrong answers. No profile
was promoted, and the full 256K performance run was skipped by the absolute quality
gate in that screening run. A separate full-context diagnostic now measures
capacity/performance while keeping the quality failure and promotion block visible.

### Thinking-mode diagnosis

With identical 4096-token output budgets and the same placement/KV/batch settings,
thinking off scored 3/9 fields and thinking on scored **8/9**. On solved allocation
correctly (B+C+F, cost 12, value 32), but returned closing stock 130 instead of 109,
despite correct packs/remainder. No answer was truncated. The schedule, allocation
and stock requests took 3.13/13.13/9.47 s with thinking on versus 1.54/4.46/6.90 s
off. This is a useful quality/latency tradeoff on three fixtures, not a general
quality pass. The remaining stock error is retained explicitly.

### Full 256K diagnostic comparison

Both profiles completed three fresh/replay pairs with exactly 261632 input tokens,
64 generated tokens, no truncation and successful midpoint retrieval. Every
replay reused 261628 tokens. The same model/runtime, Q4 KV, fit target, expert cache,
logical batch and speculation-off settings were held fixed; microbatch was the
changed launch parameter. Thinking-on quality used the same 4096-token budget.

| Metric | Microbatch 512 | Microbatch 1024 |
| --- | ---: | ---: |
| Fresh median seconds | 109.986 | **80.024** |
| Fresh range seconds | 109.462–110.511 | 79.825–80.955 |
| Fresh prefill tok/s, median | 2410.10 | **3330.56** |
| Fresh decode tok/s, median | **46.93** | 45.21 |
| Exact replay median seconds | **1.489** | 1.587 |
| Direct free VRAM minimum, MiB | 3297 | 3283 |
| Windows commit headroom minimum, MiB | 15994 | 16401 |
| Retrieval and token accounting | 3/3 fresh and 3/3 replay | 3/3 fresh and 3/3 replay |
| Reasoning fields, thinking on | 8/9 | 8/9 |

Fresh latency fell 27.2%, while prefill rose 38.2%. Fresh decode fell about 3.7%
and replay latency rose 6.6%. Both load times were about 8.7 seconds in this
follow-up, so the slower 1024 load observed in the earlier screen was not a
reproducible startup penalty. The profiles' actual quality fields and answers
matched here: both returned closing stock 130 instead of 109. The per-field
comparison found no lost passes or changed answers, but absolute quality remains
failed. This supports a prefill-heavy performance candidate, not a general quality
claim or a reason to replace the faster Strata engine from the separate study.

Normal desktop activity continued; local code validation occurred during the
first baseline run. Preserve the individual ranges rather than treating these
interactive-workstation trials as a controlled laboratory result. Historical
Studio/Strata builds and conditions differ, so do not derive a new engine ranking.

### Cleanup and repository validation

Both full-run owned processes exited and port 8086 closed. Studio remained idle,
without a loaded model or load in flight. Final device memory was **1696 MiB used /
22447 MiB free**, compared with 1697/22446 before the recovered-memory sweep.
Host commit headroom was **38754 MiB** and available physical RAM **41942 MiB**
afterward. Docker/WSL services were left intact; the WSL process was about 4.16 GiB
private / 3.14 GiB working set, with BuildKit about 368 MiB. No model process was
left resident as an incidental benchmark artifact.

The public repo gained a shared reasoning guard, per-field baseline comparison,
explicit thinking controls and fixture identities, Windows commit/free-VRAM floors,
a Strata API target, and `resource_snapshot.py` for bounded read-only diagnostics.
The CLI integration verifies both success and failed-quality evidence plus refusal
to overwrite earlier results. Validation is recorded in the work log; raw reports,
auth checks, comparisons and before/during/after counters remain in ignored local
evidence directories for later article digestion.

Resident non-mmap still crossed the commit floor in the recovered-memory window;
it did not reach inference. File size plus a reserve alone is insufficient for
admission because runtime/GPU host reservations also consume commit. The local
sweep now includes the observed baseline runtime reservation in its conservative
resident-load admission estimate and stops remaining variants after a crossing.

Each completed profile records its owned PID exit, closed port and post-stop
host/GPU counters. The first retry's three owned PIDs all exited, with roughly
22428–22488 MiB free VRAM afterward. Anonymous and invalid-key native catalog
requests returned 401; the existing key returned 200 and the expected model alias.

## Configuration and scope

RTX 4090, Windows, NVIDIA driver 610.88. Used the existing independent Unsloth
llama.cpp build **12966 / 8c5da94e7**, without updating the managed Studio build.
Device enumeration correctly identified CUDA0 as the RTX 4090. The installed
binary advertises Qwen4 support, MoE expert caching, CPU expert placement and
`mmap`, `none` and lazy loading controls. These are capabilities of this specific
build, not promises about every llama.cpp release or equivalent Strata behavior.

Servers bound to loopback on an otherwise unused port, using an existing API-key
file. Each benchmark owned and terminated only its own process. No unrelated
workload was stopped, model files removed, pagefile settings changed or persistent
inference profile replaced. Full model shard SHA-256 hashes were captured locally
before the large-model trials. Those reads warmed filesystem cache; this was not
a cold-SSD experiment.

## Initial large-model startup failures

Qwen4 used the existing UD-IQ4_XS shards, a 262,144-token slot, Q4 K/V, batch and
microbatch 1024/512, a 4352 MiB fit target, a 256 MiB expert cache and speculation
off. Lazy Engram requires mmap, so `mmap/lazy off` was included to separate
residency from changing the loading mechanism.

| Model / loading | Baseline commit headroom, MiB | Sampled minimum, MiB | Outcome |
| --- | ---: | ---: | --- |
| Qwen4, mmap + lazy | 7413 | 846 | Stopped during load |
| Qwen4, mmap + resident | 7897 | 2730 | Stopped during load |
| Qwen4, none + resident | 7747 | 54 | Stopped during load |
| Qwen3.8 27B Q4_K_M, 32K, mmap + auto-fit | 11285 | 67 | Stopped during load |
| Qwen3.8 27B, none | — | — | Skipped by resident-load admission budget |

The requested floor was 4096 MiB commit and 1536 MiB directly reported free VRAM.
No model reached inference in these trials, so there are no valid prefill,
decode, reasoning or loading-mode speed comparisons. More than 21 GiB of GPU
memory remained free during the Qwen4 startup failures. GPU capacity alone did
not establish that the process could start within the host budget.

Host commit headroom had fallen from about 21 GiB before identity reads to 7–8 GiB
at the Qwen4 startup baselines. Read-only process snapshots showed a WSL VM
footprint of roughly 33–34 GiB, with Docker buildx active at the first snapshot.
The exact split between WSL applications and reclaimable cache was not diagnosed.
Windows' commit limit also increased during this period. These observations do
not isolate the native loader's allocation mechanism or prove an auto-fit defect.

The sampling gate detected crossings but could not prevent large allocation
bursts between samples, as the low minima demonstrate. The local sweep controller
now stops remaining variants after a memory-floor failure. Resident-loading
admission checks require weight-file bytes plus the commit reserve in both
available physical RAM and commit headroom; that conservative check rejected the
27B `none` candidate before another launch. Additional large-model trials were
not used to pressure the machine further.

## Successful native embedding qualification

Existing `nomic-embed-text-v1-F16.gguf`, 274,290,656 bytes, SHA-256
`970aa74c0a90ef7482477cf803618e776e173c007bf957f635f1015bfcfef0e6`.
All layers on GPU, auto-fit off, mmap, mean pooling, one 2048-token slot and
batch/microbatch 512/512. The common `llama embed` workload sent three batches
of 32 inputs to the authenticated native endpoint.

| Trial | Client seconds | Inputs/s | Dimensions | Cosine-order sanity |
| --- | ---: | ---: | ---: | --- |
| First | 0.1827 | 175.13 | 768 | Pass |
| Warm 1 | 0.0578 | 553.72 | 768 | Pass |
| Warm 2 | 0.0547 | 584.77 | 768 | Pass |

The benchmark recorded at least **21828 MiB free VRAM** and **14424 MiB commit
headroom** during requests, with no unavailable telemetry samples. Separate
startup sampling also passed. The semantically similar pair had cosine 0.8690
versus 0.5625 for the unrelated pair. This qualifies the native HTTP path and
memory reporting on real hardware; two warm trials are not a robust throughput
study or proof of general retrieval quality. No current matched Studio/Ollama
comparison was performed, so these numbers do not establish an engine ranking.

## Artifacts and next action

Local raw evidence is intentionally ignored by Git:

- `results/raw/native-loading-20261208-084605/study.json`
- `results/raw/native-loading-27b-20261208-084959/study.json`
- `results/raw/native-embedding-20261208-085304/embedding.json`
- `results/raw/native-embedding-20261208-085304/startup-memory.json`

The local orchestration scripts are `.claude/scripts/compare_native_loading.py`
and `.claude/scripts/qualify_native_embedding.py`. The public harness and commands
are in [scripts/README.md](../scripts/README.md).

The recovered-memory retry and microbatch studies are in
`results/raw/native-loading-qwen4-20261208-090646/study.json` and
`results/raw/native-loading-qwen4-20261208-091211/study.json`.
The thinking-mode diagnosis uses `results/raw/native-loading-qwen4-20261208-091540`.
The completed full comparison is
`results/raw/native-loading-qwen4-20261208-091846/study.json`; its sibling
`quality-comparison.json`, `resources-during.json` and `resources-after.json` hold
field and resource evidence. Remaining research is representative coding/tool
quality and the unresolved stock inconsistency. The measured speed candidate was
not promoted by suppressing those failures.
[Project safety and MFlashKV assessment](../docs/offloading-research.md)
