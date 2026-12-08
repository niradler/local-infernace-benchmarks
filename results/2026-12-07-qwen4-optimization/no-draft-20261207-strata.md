# strata OpenAI-compatible retrieval

Strata 0.2.28 and engine 0.1.75.1

Qwen4 UD-IQ4_XS from local GGUF, one 256K text slot, `q4_0` KV, 32,768 GPU-resident KV cells, 4,096-token prefill chunk, and a 2,048 MiB GPU fit reserve. Native MTP was disabled. Suffix drafting was disabled with `suffix-draft=0` and `lookup-max-t=0`. The API returned zero drafted and accepted tokens for the near-256K requests.

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Estimated free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 7,588 | 158.8 | 2.48 | 1554 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 284 | 155.8 | 0.23 | 1554 |
| 16k | retrieval_first | 16808 | 30 | 3/3 | 8,048 | 158.9 | 2.30 | 1554 |
| 16k | retrieval_replay | 16808 | 30 | 3/3 | 281 | 169.6 | 0.20 | 1554 |
| 256k | retrieval_first | 260835 | 30 | 3/3 | 7,238 | 144.6 | 36.50 | 1643 |
| 256k | retrieval_replay | 260835 | 30 | 3/3 | 255 | 147.9 | 0.26 | 1643 |
| 256k | retrieval_first | 260835 | 30 | 3/3 | 6,990 | 112.1 | 37.71 | 1643 |
| 256k | retrieval_replay | 260835 | 30 | 3/3 | 138 | 90.0 | 0.44 | 1643 |

The two near-256K fresh tests had a median wall time of 37.10 s and a median prompt rate of 7,114 tok/s. The replay reused 260,830 input tokens in each trial. This is a same-workstation, unassisted-decoding result. Compare suffix lookup separately because it used the same requests with a different drafting configuration.

Free VRAM estimates subtract the 422 MiB driver reservation observed on this workstation from the original total-minus-used reading. The original run did not sample the free-memory counter directly.
