# mtp-2

Configuration changes from the control. `MarginMiB=4352`, `MtpDraft=2`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 1,512 | 112.3 | 13.14 | 2.35 | 2250 | Pass |

Load and validation took 17.2 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
