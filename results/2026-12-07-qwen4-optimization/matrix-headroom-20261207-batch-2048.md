# batch-2048

Configuration changes from the control. `Batch=2048`, `MarginMiB=4352`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 2,479 | 75.0 | 10.03 | 4.07 | 2161 | Pass |

Load and validation took 14.6 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
