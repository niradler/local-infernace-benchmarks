# microbatch-1024

Configuration changes from the control. `MarginMiB=4352`, `MicroBatch=1024`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 3,212 | 76.7 | 8.45 | 3.01 | 2145 | Pass |

Load and validation took 20.0 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
