# studio OpenAI-compatible retrieval

Studio 2026.12.3 and llama.cpp 13019

Qwen4 UD-IQ4_XS from local GGUF; one 256K text slot; q4_0 KV; MTP off; fit target 3200 MiB

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Estimated free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 2,776 | 76.5 | 6.56 | 1637 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 60 | 87.2 | 0.41 | 1637 |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 2,398 | 94.4 | 7.43 | 1637 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 78 | 97.4 | 0.36 | 1637 |
| 256k | retrieval_first | 260835 | 30 | 3/3 | 1,952 | 68.7 | 134.44 | 822 |
| 256k | retrieval_replay | 260835 | 30 | 3/3 | 41 | 49.8 | 1.25 | 822 |
| 256k | retrieval_first | 260835 | 30 | 3/3 | 1,936 | 2.2 | 148.85 | 822 |
| 256k | retrieval_replay | 260835 | 30 | 3/3 | 10 | 2.9 | 10.40 | 822 |

Free VRAM estimates subtract the observed 422 MiB driver reservation from total-minus-used. Both full-context trials returned all three codes and replay reused 260,831 tokens. The full-context run crossed the desktop floor. Decode throughput varied sharply during the run, so the raw decode range is more informative than a median of two samples.
