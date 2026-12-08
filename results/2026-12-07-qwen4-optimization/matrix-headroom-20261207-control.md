# control

Configuration changes from the control. `MarginMiB=4352`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 2,288 | 77.7 | 10.60 | 3.05 | 2621 | Pass |
| 256k | 2 | 2,289 | 73.0 | 115.62 | 1.14 | 2535 | Pass |

Load and validation took 33.2 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
