# SATA to NVMe model migration - December8,2026

Status: transfer, independent SHA256 verification, application cutover, fresh Studio sanity and authorized old-drive cleanup are complete. The optimized backend comparison is recorded separately in the December9 daily-setup report.

The same20,516,282,464-byte Qwen4 GGUF was copied fromG: (Samsung860EVO1TB SATA) toC: (Samsung990PRO2TB NVMe). Source and destination SHA256 matched. Identical seeded offsets, sizes, queue depth one and three trials were used. Windows unbuffered reads bypassed the OS file cache; neither disk was written by the benchmark.

| Read workload | G: SATA GB/s | C: NVMe GB/s | C/G ratio |
| --- | ---: | ---: | ---: |
| sequential-4MiB-QD1 | 0.5482 | 5.5735 | 10.17x |
| random-4KiB-QD1 | 0.0316 | 0.0781 | 2.47x |
| random-128KiB-QD1 | 0.2973 | 1.1349 | 3.82x |

The sequential rate improved about10.2x; random4KiB about2.4x and random128KiB about3.8x. These are observed storage improvements. They do not establish the same multiplier for model load time, prefill, generation, or full-context requests. An SSD-resident lookup path can benefit; RAM/GPU-resident decode can remain compute-bound. Queue-depth-one results include Python/Win32 overhead and are not maximum device specifications.

## Migration scope and validation

The full shared model library is483,904,114,075bytes across127 physical files, plus30 internal directory junctions and one internal file symlink. Its contents include chat/embedding, image, video, audio and3D models. Each source file was hashed while copying and its destination was independently reread and SHA256-checked before publication. All127 files and31 internal links passed. Copy/verification took1713.46s. The oldG: rollback copy was subsequently removed after Nir explicitly authorized cleanup; the sharedG: root is now a compatibility junction toC:/Models.

Active derived Strata data (19.32GiB) and the NInfer artifact (32.805GB) were also verified onC:/Models/.runtime. Matching old duplicates were removed. Manifest-based cleanup reclaimed537,451,613,742 logical bytes onG:; it removed link entries individually without traversing theirC: targets. Research intermediate artifacts remain separately onG:.

Studio scan root id3 now points toC:/Models/local-inference. Path-bearing pins, sampling defaults, auto-switch overrides and the remembered local model were updated with a private SQLite backup. Both ComfyUI configurations and active Strata source/derived paths point toC:. Three native presets passed fresh alias-triggered generation/tools checks; the daily vision preset also read7429/ellipse correctly. Existing historical benchmark paths and results remain dated rather than being rewritten as NVMe runs.

Raw storage evidence: results/raw/nvme-migration-20261208-2/storage-sata.json and storage-nvme.json. Transfer plan/progress/verified hashes are in the same directory.

## Installed native presets and later backend qualification

The first native Studio sanity produced93.48tok/s (regular vision128K),99.99tok/s (text32K), and72.50tok/s (text256K) on one256-output coding stream each. These are not controlled pre/post storage comparisons. They establish working paths and settings, not an NVMe generation-speed win.

A subsequent Seppia BF16 vision/Seal2 KV profile at128K produced roughly200tok/s and passed tools, image, the same8/9 thinking-enabled fields, and allsix near128K retrieval checks. This backend improvement is separate from the disk migration. See [December9 daily setups](2026-12-09-daily-setups.md) for the matched Ollama comparison and installed Studio connection.

The optional uncensored model's picker name is now **Qwen4 Uncensored (AD-IQ4_XS)**, under `C:/Models/local-inference/AtomicChat-Qwen4-35B-A3B-Uncensored-GGUF/`. The daily model is regular Qwen4.

Receipts: `results/raw/nvme-migration-20261208-2/{copy-complete.json,cutover.json,cleanup.json,model-rename.json}`; native preset sanity: `results/raw/studio-daily-presets-20261208/study.json`. Private settings backups remain under `%LOCALAPPDATA%/LocalInferenceBenchmarks/`.
