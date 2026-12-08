# fit-3840

Configuration changes from the control. `MarginMiB=3840`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 2,857 | 97.8 | 8.35 | 3.36 | 2312 | Pass |
| 256k | 2 | 2,633 | 78.8 | 100.41 | 0.95 | 2111 | Pass |

Load and validation took 22.1 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
