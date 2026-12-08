# cache-256

Configuration changes from the control. `ExpertCacheMiB=256`, `MarginMiB=4352`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 3,779 | 91.5 | 7.15 | 2.84 | 2234 | Pass |
| 256k | 2 | 3,116 | 76.1 | 84.95 | 0.99 | 2213 | Pass |

Load and validation took 18.9 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
