# mtp-4

Configuration changes from the control. `MarginMiB=4352`, `MtpDraft=4`

| Workload | Samples | Fresh prefill tok/s | Fresh decode tok/s | Fresh wall s | Replay wall s | Free MiB at peak | Retrieval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 16k | 2 | 1,682 | 105.3 | 12.23 | 2.65 | 2312 | Pass |

Load and validation took 17.1 s before prompt testing.
The memory floor is 1,536 MiB. Preserve the per-trial ranges in the local raw JSON when reporting outliers.
