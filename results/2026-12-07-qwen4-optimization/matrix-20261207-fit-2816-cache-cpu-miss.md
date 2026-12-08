# fit-2816-cache-cpu-miss

Configuration changes from the control. `ExpertCacheCpuShare=0.5`, `ExpertCacheMiB=384`, `MarginMiB=2816`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Estimated free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 3,659 | 106.7 | 6.91 | 2.44 | 1222 | Pass |
| 256k | 2 | 2,453 | 72.9 | 107.96 | 1.03 | 916 | Pass |

Load and validation took 25.2 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.

Free VRAM estimates subtract the 422 MiB driver reservation observed on this workstation from the original total-minus-used reading. The original run did not sample the free-memory counter directly.
