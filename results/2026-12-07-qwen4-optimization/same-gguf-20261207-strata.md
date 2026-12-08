# strata OpenAI-compatible retrieval

Strata 0.2.28 and engine 0.1.75.1

Qwen4 UD-IQ4_XS from verified local GGUF, one 256K text slot, `q4_0` KV, 32,768 GPU-resident KV cells, prefill chunk 4,096, and a 2,048 MiB GPU fit reserve. The native MTP sidecar was off. Strata's suffix lookup still drafted tokens. The engine log confirmed 11 of 14 suffix drafts accepted on the 16K probes, so this is the suffix-enabled result.

| Workload | Phase | Input tokens | Output tokens | Markers | Prefill tok/s | Decode tok/s | Wall s | Estimated free VRAM MiB at run peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16k | retrieval_first | 16809 | 30 | 3/3 | 7,002 | 245.7 | 2.60 | 1648 |
| 16k | retrieval_replay | 16809 | 30 | 3/3 | 435 | 252.5 | 0.15 | 1648 |
| 16k | retrieval_first | 16809 | 30 | 3/3 | 7,911 | 248.3 | 2.28 | 1648 |
| 16k | retrieval_replay | 16809 | 30 | 3/3 | 417 | 256.6 | 0.14 | 1648 |
| 256k | retrieval_first | 260836 | 30 | 3/3 | 7,167 | 139.8 | 36.81 | 1446 |
| 256k | retrieval_replay | 260836 | 30 | 3/3 | 333 | 170.9 | 0.29 | 1446 |
| 256k | retrieval_first | 260836 | 30 | 3/3 | 7,078 | 215.2 | 37.15 | 1446 |
| 256k | retrieval_replay | 260836 | 30 | 3/3 | 362 | 219.6 | 0.19 | 1446 |

The Windows engine warned about low committed-memory headroom at startup. A model in standby showed about 2.2 GiB of device headroom, and the near-256K test left an estimated 1,446 MiB at its sampled peak. Strata created a 19.9 GB derived trunk view and an approximately 0.8 GB dense pack from the local shards. No additional Qwen4 checkpoint was downloaded.

Free VRAM estimates subtract the 422 MiB driver reservation observed on this workstation from the original total-minus-used reading. The original run did not sample the free-memory counter directly.
