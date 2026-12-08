# studio OpenAI-compatible retrieval

Studio 2026.12.3 and llama.cpp 13019

Qwen4 UD-IQ4_XS from local GGUF; one 256K text slot; q4_0 KV; MTP off

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Estimated free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 2,736 | 77.2 | 6.59 | 976 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 73 | 99.8 | 0.35 | 976 |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 3,439 | 99.1 | 5.23 | 976 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 73 | 99.9 | 0.35 | 976 |

The 16K request crossed the desktop VRAM floor. The 256K request was skipped for this configuration.

Free VRAM estimates subtract the 422 MiB driver reservation observed on this workstation from the original total-minus-used reading. The original run did not sample the free-memory counter directly.
