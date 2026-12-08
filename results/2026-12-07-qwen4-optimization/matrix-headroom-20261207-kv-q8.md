# kv-q8

Configuration changes from the control. `Kv=q8_0`, `MarginMiB=4352`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 1,756 | 82.4 | 12.45 | 3.17 | 2330 | Pass |

Load and validation took 16.9 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
