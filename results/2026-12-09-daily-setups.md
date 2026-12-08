# Morning setup and matched Ollama comparison - December9,2026

The installed optimized connection is **Qwen4 Optimized (local Seppia)** in Unsloth Studio at http://127.0.0.1:8888. Refresh Studio so it fetches the new connection/model list. The regular Qwen4 daily model has vision and131072 context; the optional uncensored model is separate.

| Select in Studio | Context | Vision | Measured short decode | Intended use |
| --- | ---: | --- | ---: | --- |
| Qwen4-Daily-Vision-128K-Seppia |131072|Yes, BF16 projector|200-211tok/s|Daily balanced setup |
| Qwen4-Fast-Text-32K-MTP-Seppia |32768|No|287-329tok/s medians|Fast text/code with native MTP |
| Qwen4-Long-Text-256K-Seppia |262144|No|215.40tok/s, one coding stream|Large documents; Seal2 KV |

API aliases `qwen4`, `qwen4-fast-text-32k`, and `qwen4-long-context-256k` now target these connection entries. Previous native profiles remain available with `-native` appended to each alias, and their local model folders remain intact. All optimized entries are pinned first. In the picker select the entries ending **Seppia**; the older local folder entries still launch Studio's native llama.cpp backend.

**Thinking defaults on for all three optimized profiles. Explicit client choices, including off, are respected. The measured decode tables below use thinking off to make output speeds comparable; thinking adds reasoning tokens and task latency. Thinking on is the qualified accuracy setting. This is a small correctness screen, not a general accuracy certification.

## Matched measurement

Same regular Unsloth UD-IQ4_XS shards and F16 projector,131072 allocated context, one active request, temperature0, seed2741,512 output tokens, three editions each of prose/code/explanation. These speed tests use short input prompts; they are not200tok/s at a fully populated128K prompt. Both engines used quantized KV, but each used its own supported implementation: Ollama Q4_0, Seppia Seal2. Both had vision enabled; Seppia explicitly used BF16 vision because its default quantized vision failed our image fixture.

| Warm decode, median of3 | Ollama v0.40.21 | Seppia via Studio | Ratio |
| --- | ---: | ---: | ---: |
|Prose|112.69tok/s|210.82tok/s|1.87x|
|Code|115.82tok/s|200.48tok/s|1.73x|
|Explanation|112.78tok/s|204.77tok/s|1.82x|

The Ollama first prose stream was78.51tok/s; its median112.69 avoids presenting that transient slowdown as the steady baseline. Ollama kept all42/42 layers onGPU. The GPU_OVERHEAD hint was5632MiB, but did not change its placement. No manually forced CPU layers were used. This is the measured local configuration comparison; it does not prove the best possible Ollama settings have been exhausted.

Seppia daily warm TTFT was approximately0.08-0.13s on these short prompts. Cold startup is separate: the measured first request was6.20s for daily and22.69s for fast MTP, including model initialization and first CUDA work. The first32K/256K request may also create its quantization cache. A faster disk does not remove compilation/initialization time.

## Accuracy, tools, vision and context

- Ollama128K and Seppia daily128K each passed both mock tool calls and the7429/ellipse image fixture.
- Both scored3/9 checked fields with thinking off and8/9 with thinking on. The remaining failure is stock reconciliation: closing130 instead of109. This is a known shared error, not a clean accuracy pass.
- Seppia fast32K MTP scored6/9 off and8/9 on, and passed both tool calls. This does not establish that MTP improves quality in general; outputs depend on the verified runtime/profile.
- Seppia daily BF16 vision passed allsix near128K retrieval requests: three first prompts,11.52-11.61s, and three cache replays,0.183s median. Prompt-token counts are in the raw receipt. Retrieved text is synthetic; the image check is a separate short request.
- The long256K preset uses the same Seal2 plain flags as the previously qualified near256K study; its final Studio check passed both tools and8/9 thinking-enabled fields. A260826-token first retrieval took20.57s and replay0.172s, both correct. This is one new pair, alongside the earlier three-pair qualification.
- DFlash2 Seal2 scored5/9 thinking on in earlier testing, so it is excluded from daily presets. The article's580tok/s DFlash2 FP8 result was a different text-only profile. Basalt's main engine rejected4090SM89; MFlashKV's supported hardware path did not fit this workstation. Strata's automatic cache exhausted Windows commit. None is claimed as an installed winner.

## Memory and cleanup policy

Nir requested practical limits. Earlier1536MiB freeVRAM/4096MiB commit are warning margins, not proof a run is unusable. Final Ollama measurement allowed256MiB freeVRAM and1024MiB commit as hard floors, plus runtime/OOM failure. Its transient freeVRAM minimum394MiB and commit3120MiB would have been excluded by the old policy. Seppia daily via Studio retained3859MiB freeVRAM and8939MiB commit; fast MTP retained1823MiB and8993MiB. The standalone daily full-context run retained3131MiB VRAM and8555MiB commit. No pagefile settings changed.

All optimized profiles share one gateway-owned model worker. Selecting another optimized entry unloads the previous worker. Idle unload is120seconds, checked every60seconds, so it occurs within120-180seconds of inactivity. The small authenticated loopback listener stays ready on8091; it holds no model when idle. Studio stays on8888. No login startup task or Windows service was installed.

If Windows or the gateway restarts, run `python -X utf8 .claude/scripts/start_fast_gateway.py` from `G:/Projects/local-infernace-benchmarks` before selecting these profiles. The launcher loads its key from the user-private configuration; no secret is in this repository. Before switching to a native fallback or another GPU app, wait for idle unload or use the authenticated `/admin/unload` endpoint. Native Studio and external engines have separate lifecycles.

## Evidence and implementation

- `results/raw/ollama-parity-20261208-223709/study.json`: completed matched baseline, all nine streams, both thinking screens, tools/image, memory and cleanup.
- `results/raw/seppia-vision-bf16-20261208-223253/plain-seal2/profile.json`: complete daily BF16 vision standalone qualification and six long-context requests.
- `results/raw/studio-seppia-20261208-224359/study.json`: actual Studio connection routing, nine streams per profile, both thinking screens and tool/image checks.
- `results/raw/studio-seppia-long-20261209/study.json`: final long-preset routing/context/idle receipt.
- `examples/workstation-4090/seppia-registry.json`: pinned weights and exact profiles. All weights are hardlinks to verifiedC:/Models files, with no additional model-byte allocation.
- `scripts/workstation_models.py` and `scripts/workstation_gateway.py`: optional Seppia adapter, per-profile image guard, real streaming usage, authenticated unload, existing cache/lazy/idle lifecycle.42 local tests, Ruff and compile checks passed.

The portable Seppia v0.6.3 CUDA12.8 release and official Ollama archive were hash verified. No remote model code was enabled. Gateway/worker bind only loopback, require bearer authentication, and never log prompts or keys. Seppia's BSL1.1 terms remain relevant for commercial redistribution/use. The independent NVMe migration and cleanup are documented in [the migration report](2026-12-08-nvme-migration.md).

## Final cleanup verified

Automatic idle unload was observed without a manual unload request: after145seconds theGPU was1981MiB used/22162MiB free. A final `qwen4` alias request throughStudio returnedREADY from `external::local-seppia-4090::Qwen4-Daily-Vision-128K-Seppia`; its worker was then explicitly unloaded.

Final sanity: no Seppia, Ollama, native llama-server or Strata engine process remained. Benchmark ports8087/8891/11435 were closed. Studio8888 and the lightweight lazy gateway8091 remain ready. GPU1974MiB used/22169MiB free, Windows commit headroom32033MiB and physical available41822MiB. Missing/wrong gateway keys returned401; an image sent to the text-only preset returned400 before loading a worker. Authentication was preserved throughout.

Cleanup receipt: `results/raw/studio-seppia-20261208-224359/final-cleanup.json`; alias receipt: `alias-smoke.json` alongside it. Final read-only WSL/host snapshot: `results/raw/resources-final-20261209.json`. The listener is intentionally available for morning use, with no resident model. No unrelated application orWSL instance was stopped.

Machine-readable, shareable measurements: [sanitized result bundle](2026-12-09-daily-setups.json). It retains per-trial timings, usage, quality checks, context receipts and cleanup; excludes credentials, user chat data and private launch configuration. The earlier enforced-thinking experiment is superseded by default-on behavior; explicit off is respected.42 tests pass.

Default-on behavior was live-verified: an omitted thinking option emitted84 reasoning tokens; explicit `chat_template_kwargs.enable_thinking=false` emitted0. Both requests completed, and the worker was unloaded. This supersedes the earlier enforcement experiment.
