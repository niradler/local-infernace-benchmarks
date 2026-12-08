# kv-f16-no-flash

Configuration changes from the control. `Kv=f16`, `MarginMiB=4352`, `NoFlashAttention=True`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 620 | 43.1 | 32.74 | 5.90 | 2306 | Pass |

Load and validation took 12.3 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
