# strata OpenAI-compatible retrieval

Strata 0.2.28 and engine 0.1.75.1

Qwen4 UD-IQ4_XS from the local GGUF, one text-only 256K slot, q4_0 KV, 32,768 GPU-resident KV positions, 4,096-token prefill chunks, and a 2,560 MiB GPU reserve. Native MTP and suffix lookup were disabled. The API reported zero proposed and accepted draft tokens in both workloads.

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 7,561 | 34.9 | 3.18 | 1945 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 209 | 115.7 | 0.29 | 1945 |
| 256k | retrieval_first | 260835 | 30 | 3/3 | 6,996 | 108.3 | 37.88 | 1891 |
| 256k | retrieval_replay | 260835 | 30 | 3/3 | 239 | 114.1 | 0.33 | 1891 |

## Reasoning spot check

| Task | Score | Failed fields |
| --- | ---: | --- |
| dependency schedule | 2/2 |  |
| constrained allocation | 0/3 | items, cost, value |
| long-context stock reconciliation | 1/4 | closing, packs, remainder |
