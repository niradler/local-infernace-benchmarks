# Strata vision follow-up

The existing F16 GGUF projector is configured on the CPU in the isolated Windows Strata profile. Both direct PNG requests correctly returned red, blue, in 0.55 s and 0.17 s. The saved Studio Custom connection also returned red, blue. That proxy request waited behind the long benchmark and took 15.44 s, so its latency includes queueing.

With vision enabled, a fresh 260,835-token text request took 37.30 s, recovered all three markers, and generated 30 tokens at a reported 135.4 tok/s. Prefill was 7,078 tok/s. The sampled minimum free VRAM was 2,162 MiB. The prior text-only profile at the same 2,560 MiB reserve took 37.88 s. This one-run comparison shows no material text slowdown with the CPU vision reader. The earlier tuned llama.cpp result was 84.95 s for 261,632 input and 64 output tokens, and its verification run was 112.07 s. These differ in output budget and runtime version.

An intervening Studio image request replaced Strata's single conversation state before the retrieval replay. The replay therefore reprocessed the full text and took 37.20 s. It cannot measure prefix reuse. The recorded fresh request completed before that image request ran.

The quality response included an initial incorrect stock JSON followed by a corrected JSON that gives released 204, closing 109, nine packs, and one remaining unit. The original parser spanned both JSON objects and rejected the whole response. The parser now takes the last complete JSON object. Under that policy the vision-enabled spot check scores 6/9. Both the original grader output and corrected assessment are retained. This scoring correction does not establish a quality gain from enabling vision.

## Studio installation result

The supported Studio updater completed successfully. The latest packaged Python version remains 2026.12.3, with a Strata adapter pinned to 0.2.23 and Linux-only support. Its managed engine picker still rejects Windows. Upstream main documents a newer Windows adapter. The configured and verified route on this machine is the saved Qwen4 Strata (local) Custom connection. Fully managed Strata selection remains blocked on obtaining a Studio release containing that adapter.

The updater also changed the llama.cpp binary from build 13019 to 13029. The earlier llama.cpp timings belong to 13019. No full llama.cpp performance qualification was run on 13029 in this follow-up.

Raw evidence is stored under results/raw in strata-vision-20261207.json, studio-strata-vision-20261207.json, vision-cpu-20261207-strata-256k.json, and vision-cpu-20261207-strata-quality-final-answer.json.

The 120-second Strata watchdog automatically unloaded the model and vision worker. The model catalog reported unloaded and no strata.exe, strata-vision.exe or llama-server.exe remained. Device-wide free VRAM measured 22,163 MiB. The standalone HTTP host was then stopped. Studio remained on loopback. Evidence is in results/raw/strata-vision-idle-20261207.json.
