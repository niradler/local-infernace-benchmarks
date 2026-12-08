# Article brief

## Working angle

**What it takes to run Qwen4 at 256K on a desktop RTX 4090**

The most useful comparison held the RTX 4090, the local Unsloth Qwen4-35B-A3B UD-IQ4_XS weights, the text prompt, output length, KV format, and speculation mode fixed. Headless Strata completed the fresh near-256K retrieval in 37.10 seconds median. Studio's tested text configuration took 141.64 seconds. Both recovered all three codes in 30 output tokens. Then a separate native Studio sweep found an everyday vision-capable profile with a 256 MiB expert cache. It handled 261,632 input tokens and 64 generated tokens in 84.95 seconds median with 2,213 MiB actually free at peak. [Engine and Studio comparisons](comparison.md)

## Suggested sequence

1. **Set the practical target.** A single 262,144-token slot on a 24 GiB card attached to the desktop, with 1.5 GiB actually free at the sampled peak. Explain why the driver-reserved 422 MiB had to be excluded and why load-time fit cannot predict every peak.
2. **Show where the time goes.** Report fresh prompt processing, generation, and identical prompt replay. The daily Studio profile delivered 3,116 prefill tok/s and 76.1 output tok/s on the forced-length native workload. A replay reused 261,628 input tokens and took 0.99 s.
3. **Compare useful optimizations.** At the same 4,352 MiB fit target, a 256 MiB expert cache cut native fresh wall time by 26.5%, from 115.62 to 84.95 s. A different setup gave half the cache misses to the CPU and slowed from 62.58 to 107.96 s. That aggressive setup crossed the memory floor in both variants. Higher KV precision and disabling Flash Attention have their own controlled 16K evidence.
4. **Explain the engine win.** Strata used a GPU-resident 32K KV window, pinned host capacity for the rest, phase-aware expert placement, a model-specific derived layout, and larger prefill chunks. The live comparison measures their combined effect. The offline Qwen4 trace gives an independent view of locality and eviction.
5. **Inspect quality before promoting speed.** MTP depth two raised decode from 77.7 to 112.3 tok/s while the matched reasoning check fell from 3/9 to 1/9. It started a task before a prerequisite finished. Cutting routing from eight to four experts improved prefill by about 11%, but the model returned an infeasible allocation and made a larger inventory error. Both routing profiles scored 3/9. The fixed score hid meaningful degradation visible in the actual answers.
6. **Discuss the limits and next questions.** Two performance repeats and a small quality fixture are screening evidence. Some mechanisms were replayed offline, and the 256K probes were synthetic. The local model retains vision and uses the same GGUF. The Wez and PickleEngine results used an RTX 5090 and a different NVFP4 checkpoint. The 30-case coding-harness result is a separate test.

## Evidence to cite

| Claim | Evidence |
| --- | --- |
| Matched engine throughput, replay, full token accounting | [Strata raw-study summary](no-draft-20261207-strata.md), [Studio raw-study summary](matched-headroom-20261207-studio.md) |
| Performance against actual VRAM headroom | [Studio comparison and direct free sampling](comparison.md) |
| A narrow local quality regression and its actual answers | [Quality guard](quality.md), [Reduced router top-k experiment](approximate-routing.md) |
| Why weights and sparse tables deserve different policies | [Dense graph residency](dense-graph.md), [Qwen4 expert traces](route-trace.md), [Engram row locality](engram-locality.md) |
| Which proposed ideas survived, failed, or remain open | [H1–H24 evidence ledger](hypotheses.md) |
| External benchmarks and cross-workstation caveats | [Wez, PickleEngine and harness review](blackwell-engine-and-harness.md) |

Keep OpenAI retrieval and native forced-length numbers in separate tables. For latency and headroom, retain engine version, checkpoint provenance, prompt and output lengths, number of runs, warm or cold status, sampler units, and the actual minimum free memory. For quality, publish the answer key, the exact task and output budget, and examples of wrong answers on the control as well as the optimized profile.

## December 8 follow-up evidence

Use the [consolidated native study](../2026-12-08-native-loading.md) for the new
loading, microbatch, thinking and WSL-resource results. Keep its build 12966
measurements separate from the December 7 Studio and Strata tables.

- Eager/non-mmap loading was rejected on host commit, including after WSL memory
  recovered. A weight-file size is not a complete startup-memory budget.
- At 16K, doubling microbatch improved fresh latency 12–14% but slowed decode and
  exact replay. The full 256K follow-up reduced fresh latency 109.99 to 80.02 s
  (27.2%) across three runs each, with slower replay/decode and identical 8/9
  thinking-on quality. Report workload mix rather than a single speedup.
- Equal 3/9 reasoning scores hid a worse allocation answer. Thinking on improved
  the same fixtures to 8/9 at higher latency, with a remaining inconsistent stock
  result. Publish the wrong answer as well as the gain.
- WSL VM footprint was not a constant allocation by containers. Guest/cgroup and
  host counters, plus observed reclaim, were needed to identify the actual budget.
- The public runner now has per-field baseline comparisons, explicit thinking
  controls, fixture identities, commit/VRAM floors and a read-only resource snapshot.
  Full 256K diagnostic measurements and verified process/port cleanup are recorded
  in the consolidated report. They do not erase failed reasoning checks.

The exact raw artifacts and commands are indexed in that report and the local
`.claude/docs/local-inference.md` work log. These are article evidence notes, not
a drafted claim that every optimization is safe or faster on other hardware.

## Remaining evidence and setup limits

- **Studio's built-in Strata manager:** The installed Studio reports its managed Strata integration as Linux x86-64 only. The Windows trial ran Strata as a separate local process and verified an actual chat through the saved Studio Custom connection. The owner session and accepted reasoning setting resolved the initial integration errors. [Runtime handoff](studio-runtime-handoff.md)
- **Blackwell repositories:** Wez and PickleEngine target the RTX 5090 and a separate NVFP4 checkpoint. Reproducing their numbers needs compatible hardware and the exact benchmark inputs. The reported harness comparison also needs the authors' exact task IDs and settings.
- **Workstation limits:** The 2,048 MiB Strata reserve crossed the chosen floor on a later 16K trial at 1,501 MiB directly measured free. A 2,560 MiB reserve retest took 37.88 s at near-full context and directly measured 1,891 MiB free. The saved Studio alias finished a separate 112.07 s run with 2,265 MiB free. [Runtime handoff](studio-runtime-handoff.md)
- **Idle resources:** Studio had idle unload disabled. A two-minute policy released the chat model and its process automatically, freeing about 18.5 GiB of device-wide VRAM. The Studio host stayed available at 115 MiB working set. No model runtime was left running. [Idle measurements](studio-runtime-handoff.md#idle-policy)
- **Research limits:** The trace and dense graph establish specific local mechanisms. Learned live scheduling, a portable multi-architecture compiler, and equal-budget storage-tier comparisons remain open. The [H1–H24 ledger](hypotheses.md) states the evidence and the test needed for each.


## December8 article update: 300tok/s is real, but specify the task

The new [method matrix](../2026-12-08-method-matrix.md) supersedes open claims
about not reaching300tok/s. On the same local Qwen4 GGUF and RTX4090, Seppia's
three512-output-token coding streams measured227.23tok/s plain,336.51 with native
MTP, and580.25 with DFlash2 (median). These are short-input, concurrency-one,
thinking-off decode rates after first output. They are neither256K-depth decode
rates nor aggregate multi-user throughput. The code was output-capped and not
executed, so this is not a coding-accuracy result. One cold/outlier stream remains
in the samples rather than being dropped.

At full depth the FP8 profile retrieved all markers but failed the free-VRAM
floor. Seal2 completed three fresh/replay pairs per profile at260,839 input/30
output tokens in about20.3-20.5s fresh. Do not compare that directly by percentage
with Studio's forced261,632/64 workload. DFlash2+Seal2 degraded the thinking-on
allocation from correct B,C,F to infeasible D,F and fell8/9 to5/9 fields. Reject
that combination as the default despite its impressive short coding speed.
Plain Seal2 has more margin; MTP passed with only40MiB above the chosen floor.

The installed Studio b13029 repeated the microbatch experiment: full fresh
latency84.806 to63.988s,24.5% lower, with slower decode/replay and8/9 quality.
Twelve cache/CPU/KV/batch/Flash/MTP screens are now complete. These differ from the
previous day's build and prompts; keep historical measurements dated.

Two useful corrections to generic offload advice came from direct measurement:

- The model drive is a SATA860EVO: unbuffered sequential0.548GB/s and random4KiB
  QD1 about0.0325GB/s. Assuming7GB/s NVMe understates its offload cost.
- Pinned transfer measured23.919 versus17.857GB/s pageable,1.339x. Bit-exact
  double buffering reduced a copy/GEMM fixture's wall time3.6-16.0%; those mechanics
  are not an observed LLM speedup.

Quantization also needs positive backend evidence. The first Nomic run silently
fell back to CPU. After CUDA discovery was fixed and verified, Q4 improved warm
embedding throughput34.5% versusF16 whileQ8 slowed7.9%. All four semantic top1
fixtures passed, butQ4 vectors deviated materially. Neither outcome establishes
Qwen weight-quantization quality or a universal quantized-kernel speed ordering.

Tensward's Dense27B baseline completed16/16 mixed requests,43.9 generationtok/s;
351.7 totaltok/s includes input. Its optimizer offered no TTFT change. The local
Qwen4 attempts encountered startup/Windowscommit limits; failed attempts and
runtime preparation are evidence, not optimizer victories. Basalt's actualSM89
build guard failed; MFlashKV's Hopper/RDMA/exclusiveNVMe requirements exclude this
workstation. The [coverage ledger](../2026-12-08-method-coverage.md) distinguishes
measurements, failures and hardware exclusions.

The separately requested uncensored AtomicChat Qwen4 is installed under alias
`qwen4-uncensored`. Full256K retrieval/resource qualification, two mock tools,
and image number/shape extraction passed; thinking-on quality remains8/9. Treat
this as a functional setup result for a different checkpoint, not an optimization
win over the original weights. Hashes, settings and fresh-load verification are
in the Studio setup guide and raw evidence.


## Copyable writing prompt with absolute paths

```text
Write a follow-up to my published local-inference post, based on our real RTX4090 offloading and optimization research. Match the existing post's English language and practical, candid voice. Explain terms briefly and avoid marketing claims.

First read https://blog.niradler.com/rebuilding-local-inference and its publicly visible reader comments, if available. Use it for continuity: distinguish December7 claims from December8 follow-ups, avoid repeating the whole original post, and identify corrections explicitly. Do not invent comments or post replies. The page was fetched directly after the web-reader failed; local text snapshot: G:\Projects\local-infernace-benchmarks\tmp\prior-blog-post-20261208.txt. If comments are inaccessible, state that limitation.

Read these local evidence files first (all paths are absolute):
1. G:\Projects\local-infernace-benchmarks\results\2026-12-07-qwen4-optimization\article-brief.md
2. G:\Projects\local-infernace-benchmarks\results\2026-12-08-method-matrix.md
3. G:\Projects\local-infernace-benchmarks\results\2026-12-08-method-coverage.md
4. G:\Projects\local-infernace-benchmarks\results\2026-12-08-native-loading.md
5. G:\Projects\local-infernace-benchmarks\docs\offloading-research.md
6. G:\Projects\local-infernace-benchmarks\docs\unsloth-studio-qwen4.md
7. G:\Projects\local-infernace-benchmarks\docs\workstation-model-lifecycle.md

Use G:\Projects\local-infernace-benchmarks\.claude\docs\local-inference.md for execution history and unresolved items. Verify disputed numbers against the exact raw directories cited in the reports under G:\Projects\local-infernace-benchmarks\results\raw\. Raw files are local evidence and may not be committed to Git.

Suggested story: what offloading really costs; why this machine's G: model drive is SATA despite the earlier post describing local NVMe; do not infer that every drive is SATA; RAM/VRAM/Windows commit and WSL reclaim; which tuning changes helped; why genuine 300+tok/s short-request generation can coexist with much slower full-context work; and what quality checks rejected despite impressive speed. Include native llama.cpp, Strata and Seppia where the evidence supports them. Mention Tensward only if the completed evidence demonstrates a useful advantage over the alternatives; otherwise omit it from the article and leave its evaluation in the research notes. Distinguish NInfer initialization failures and Basalt/MFlashKV compatibility exclusions. Cover pinned transfer, CPU experts/hot-expert caching, KV precision, batching, prefix reuse and speculative decoding. Mention the separate working qwen4-uncensored setup only as a different checkpoint, not a causal optimization result.

Keep short-input decode, prefill, end-to-end latency, cached replay and aggregate throughput separate. Do not present configured 256K capacity as a256K-depth generation measurement. State token counts, repeats, build/checkpoint and relevant resource gates beside comparisons. Do not compare percentages across unmatched workloads or describe 8/9 reasoning as a complete pass. Highlight DFlash2+Seal2's lost correct allocation fields. Preserve failed runs, unsupported methods and remaining unqualified configurations. Do not claim a successful Tensward-kept optimization if none was produced.

First provide brief editorial comments on the existing post: what remains valid, what needs a dated update, and what needs correction. Then produce a publishable follow-up draft with a small results table, a compact methodology/limitations box, and source links next to factual claims. Separate our measurements from upstream reports. No fabricated benchmarks, broad safety guarantees, secrets or private API keys. Deliver the draft for review; do not publish. Save it at G:\Projects\local-infernace-benchmarks\docs\articles\local-ai-offloading-4090.md.
```


Editorial direction from Nir: mention Tensward in the article only if it was
helpful over the alternatives. Workload validation alone is insufficient to
feature it as a performance recommendation. Preserve its full evaluation in
research notes even if it is omitted from the publishable story.


### Existing published post and comment context

Reference: https://blog.niradler.com/rebuilding-local-inference (December7).
The normal web reader failed, but direct public HTML retrieval succeeded; its
local extracted-text snapshot is `G:/Projects/local-infernace-benchmarks/tmp/prior-blog-post-20261208.txt`.
The existing post is English and already covers the initial Strata comparison,
expert caching,9-field quality guard and trace replay. The follow-up should focus
on new measurements and corrections, especially actual G: SATA placement,
full256K microbatch qualification and genuinely reproduced short-request300+tok/s.
Read accessible reader comments separately; their existence/content is not assumed.

The fetched HTML contained no visible reader-comment section or common comment
widget. This is an access observation, not proof that no comments exist elsewhere.
Editorial comments should be our evidence-based suggested updates, clearly distinct
from reader comments. Do not post comments or modify the live article.


Final Tensward evidence update: Qwen4 ext4/8GiB retest completed two16/16 GPU
windows with resource gates passing,104.93/101.01 outputtok/s over whole windows.
The later all-CPU calibration was interrupted during requested wrap-up; full
analysis/optimizer did not complete and no kept win exists. Omit from main blog
story as Nir requested; the detailed evaluation remains in the coverage ledger.


## New evidence: moving the library to NVMe

Nir authorized the full G: shared library migration toC: and requested updated
results. Use [the NVMe migration report](../2026-12-08-nvme-migration.md), absolute
path `G:/Projects/local-infernace-benchmarks/results/2026-12-08-nvme-migration.md`,
as an additional writing-prompt source. The verified same-file storage ablation
measured5.573vs0.548GB/s sequential (~10.2x), random4KiB~2.4x and128KiB~3.8x.
Do not turn those into an LLM speedup claim. Read that report's current status
before saying the migration or runtime qualification is complete. The original
post's storage discussion needs a dated correction: the original model files
were on G:SATA; the newly selected C:drive is NVMe. Both drive types existed in
the workstation, but path placement determines which one inference used.


## December9 correction for the follow-up writing prompt

Add `G:/Projects/local-infernace-benchmarks/results/2026-12-09-daily-setups.md` to the mandatory source files. The morning connection is now actually Seppia through Studio: daily regular vision128K medians210.82/200.48/204.77tok/s versus matched Ollama112.69/115.82/112.78; fast32K MTP medians287.46/329.29/312.99. Keep short-prompt decode separate from full128K/256K latency and first-load time. Both daily engines scored3/9 thinking off,8/9 on; do not describe accuracy as perfect. BF16 vision fixes a reproduced default-quantized vision error. DFlash2 Seal2 remains rejected. NVMe migration and537.45GB logical old-drive cleanup are complete; measured10.2x sequential reads are not a decode-speed multiplier. Mention Tensward only if later evidence proves a useful advantage; none is established here. Continue to reference https://blog.niradler.com/rebuilding-local-inference and its supplied text snapshot; no reader comments were visible in the fetchedHTML, so invent none.


## Copy to the blog writer: final setup and default-thinking correction

Use `G:/Projects/local-infernace-benchmarks/results/2026-12-09-daily-setups.md` as the latest source of truth. The selected daily setup is regular Qwen4 UD-IQ4_XS, Seppia through Unsloth Studio,131072 context, BF16 vision, Seal2 KV, no speculative drafter,19GB GPU budget,1024MiB host expert budget, host/disk KV off, one lazy worker with120-180s idle release. Thinking now defaults ON for all optimized presets; explicit client off is respected. The published210.82/200.48/204.77 short-prompt decode medians were measured with Thinking OFF before that policy change; do not present them as a measured always-thinking task-completion or visible-answer speed. MatchedOllama medians112.69/115.82/112.78 also used thinkingoff. Thinkingon retained8/9 fields on both; stockclosing130vs109 remains. Fasttext32KMTP medians287.46/329.29/312.99,also thinkingoff speed measurements; long256K260826-tokenfirst20.57s/replay.172correct. These are conditional local measurements, not a universal speed guarantee. BF16 vision fixed an actual quantized-vision error. Allworkersunloaded, gateway+Studioready, modelsC:/Models. Link prior article https://blog.niradler.com/rebuilding-local-inference; no reader comments were visible, so invent none. ExcludeTenswardfrommainstorybecause no advantage was established; do not call DFlash2Seal2qualified.

Final preference correction: Thinking defaults ON; never override an explicit client setting. Live check: omitted option84 reasoning tokens; explicit off0. The result bundle records this current policy and labels the earlier forced-on experiment superseded.
