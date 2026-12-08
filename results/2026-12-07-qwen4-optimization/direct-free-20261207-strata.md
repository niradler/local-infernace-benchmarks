# strata OpenAI-compatible retrieval

Strata 0.2.28 and engine 0.1.75.1

Qwen4 UD-IQ4_XS from local GGUF; one 256K text slot; q4_0 KV requested; drafting off

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 7,813 | 72.3 | 2.66 | 1501 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 298 | 178.8 | 0.19 | 1501 |

The 16K request crossed the desktop VRAM floor. The 256K request was skipped for this configuration.
