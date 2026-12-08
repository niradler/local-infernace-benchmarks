# Studio runtime and workstation handoff

## Daily Studio profile

Use `qwen4-256k` or **Qwen4 35B (256K)**. The saved variant uses the existing UD-IQ4_XS shards and projector, one 262,144-token slot, Q4 KV, Flash Attention, lazy Engram, a 4,352 MiB load-time fit target, and a 256 MiB expert cache. MTP is off.

The two tuning trials took 84.90–85.01 s and left 2,213 MiB free at peak. The saved alias cold-loaded the same settings, returned `42` through Studio, interpreted the PNG fixture, and completed an independent native 261,632-input/64-output run in 112.07 s. That run left 2,265 MiB free and replayed 261,628 prompt tokens in 1.14 s. Keep the validation rerun visible when quoting the tuned median. [Studio comparison](comparison.md)

## Headless Strata in Studio

**Vision follow-up:** The CPU projector passed direct and Studio-proxied PNG requests. Vision-enabled Strata retained 37.30 s near-full text latency and 2,162 MiB free VRAM. The supported Studio updater kept package 2026.12.3 and its Linux-only Strata adapter, so the tested Windows route remains the saved Custom connection. The update changed llama.cpp to build 13029, whose performance is unqualified. [Vision follow-up and blockers](strata-vision.md)

### Upstream clarification

The December 7 follow-up found that current upstream Studio documentation already supports managed Strata on Windows x64 as well as Linux. This differs from the installed Studio engine catalog observed during the benchmark. Check the installed version against upstream before proposing a new engine integration. Strata's updated 0.2.28 release also documents Qwen4 vision support, including UD GGUF builds. The local benchmark deliberately used text-only Strata, so its vision correctness and 256K memory margin remain unverified here. [Studio engine integration](https://github.com/unslothai/unsloth/blob/main/studio/INFERENCE_ENGINES.md#server-engines), [Strata release](https://github.com/Niko1221/Strata/releases/tag/v0.2.28)

Studio's native Strata installer reports Linux-only for this installation. The separate Windows headless engine passed an authenticated chat routed through the saved **Qwen4 Strata (local)** Custom connection at `http://127.0.0.1:8891/v1`. The direct Strata run at a 2,560 MiB reserve took 37.88 s and left 1,891 MiB free for the full matching retrieval. It returned all three codes in 30 output tokens and reported zero drafts. [Strata follow-up](reserve-2560-20261207-strata.md)

The first connection save attempt used the existing Studio API key. Studio requires an owner session for provider configuration, so the verification used the normal owner login. The next attempt sent `reasoning_effort=off`. Studio's chat transport accepts `none`; the corrected end-to-end request returned `42` through the saved connection.

From the workstation checkout, use `& .claude/scripts/switch_qwen4_runtime.ps1 -Runtime Strata` to run the separate headless text engine and select its connection in Studio. Use `-Runtime Studio` to stop Strata and exercise the daily local alias. The Strata profile uses a 2,560 MiB reserve, lazy startup, and a 120-second idle model unload. Keep only one full-size model active.

## Idle policy

Studio's chat and media timeouts had both been zero, which disabled automatic unloading. Both are now 120 seconds. Studio drops the saved KV state on chat unload to release RAM as well as device allocations. Exact-prefix replay benefits apply while the model remains loaded. A request after the idle timeout cold-loads the model. Studio itself can remain available on loopback independently of its model process.

The chat watchdog removed its llama-server child automatically 131.8 s after the first idle poll. The loaded child showed 20,408 MiB working set and 22,523 MiB private memory. No llama-server or Strata engine process remained. Studio's loopback host used 115 MiB working set, and device-wide used VRAM fell from 21,654 to 2,697 MiB. The remaining GPU usage was system-wide. The tested chat workload confirms automatic teardown. The media timer and separate Strata idle policy were checked in saved settings. Neither had an additional loaded-idle cycle in this final qualification.

A 2 GB llama-server working set can occur during loading, while a model stays resident, or when Windows trims the process's resident pages. A process RAM figure does not identify its KV or GPU allocations. With no loaded model, this workstation's measured setup has no llama-server child. The standby policy preserves installed model files.
