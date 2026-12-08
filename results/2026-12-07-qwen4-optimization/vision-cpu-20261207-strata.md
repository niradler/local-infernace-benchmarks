# strata OpenAI-compatible retrieval

Strata 0.2.28 and engine 0.1.75.1

Qwen4 UD-IQ4_XS from local GGUF; one 256K text slot; q4_0 KV requested; drafting off

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 7,712 | 81.1 | 2.69 | 2197 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 292 | 173.7 | 0.20 | 2197 |
| 256k | retrieval_first | 260835 | 30 | 3/3 | 7,078 | 135.4 | 37.30 | 2162 |
| 256k | retrieval_replay | 260835 | 30 | 3/3 | 7,091 | 133.3 | 37.20 | 2162 |

## Reasoning spot check

| Task | Score | Failed fields |
| --- | ---: | --- |
| dependency schedule | 2/2 |  |
| constrained allocation | 0/3 | items, cost, value |
| long-context stock reconciliation | 4/4 | Final corrected JSON |

The initial grader rejected two complete JSON objects in one response. Scoring the final corrected object gives 6/9 overall. The replay ran after an intervening image request replaced the single-slot prefix and therefore reprocessed the text. See [vision follow-up](strata-vision.md).
