# kv-f16

Configuration changes from the control. `Kv=f16`, `MarginMiB=4352`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 1,270 | 70.5 | 16.55 | 3.52 | 2360 | Pass |

Load and validation took 12.1 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
