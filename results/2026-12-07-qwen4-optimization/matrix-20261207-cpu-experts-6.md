# cpu-experts-6

Configuration changes from the control. `CpuExpertLayers=6`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Estimated free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 2,649 | 85.1 | 9.27 | 2.97 | 1097 | Pass |

Load and validation took 15.5 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.

Free VRAM estimates subtract the 422 MiB driver reservation observed on this workstation from the original total-minus-used reading. The original run did not sample the free-memory counter directly.
