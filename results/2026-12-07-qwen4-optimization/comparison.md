# RTX 4090 optimization results

The two comparisons use Qwen4-35B-A3B UD-IQ4_XS from the same local shards, one 262,144-token slot, and sequential runs. The Studio native probes force exactly 64 output tokens for 261,632 input tokens. The engine-to-engine probes send the same three-code retrieval requests through the OpenAI-compatible APIs, where output lengths and engine token accounting can vary. The desktop memory threshold is 1,536 MiB free at the sampled peak.

## Headless Strata versus Studio

Both engines processed the same 260,835 input tokens and returned all three codes in 30 output tokens on both fresh requests. Both used q4_0 KV and no speculation. Strata reported zero draft tokens. Studio ran with speculation off and its API left those counters absent.

| 256K text engine | Fresh seconds | Fresh prefill tok/s | Fresh decode tok/s | Replay seconds | Estimated free VRAM MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Strata, both drafters off](no-draft-20261207-strata.md) | 36.50–37.71 | 6,990–7,238 | 112–145 | 0.26–0.44 | 1,643 |
| [Studio CPU/CUDA auto-fit, 3,200 MiB](matched-headroom-20261207-studio.md) | 134.44–148.85 | 1,936–1,952 | 2.2–68.7 | 1.25–10.40 | 822 |

Strata completed the fresh retrieval 3.82× as fast by median wall time. Its 32K device-resident KV window, host tier, expert layout, and 4,096-token prefill chunks differ from Studio's allocation and kernels. This comparison estimates the combined effect of each working configuration. Individual mechanism effects require ablations. The [separate suffix-lookup trial](same-gguf-20261207-strata.md) had a 36.98 s near-full median and about 1,446 MiB free. On two 16K runs it reached 246–248 output tok/s versus about 159 with both drafters off.

A later 2,048 MiB reserve probe measured 1,501 MiB free at 16K and skipped the full prompt. Raising Strata's reserve to 2,560 MiB gave a fresh 256K time of 37.88 s, 6,996 prefill tok/s, 108.3 decode tok/s, 0.33 s replay, and 1,891 MiB of directly measured headroom in one run. Its reasoning score was 3/9. [Lower-reserve probe](direct-free-20261207-strata.md), [Higher-reserve probe](reserve-2560-20261207-strata.md)

## Studio native 256K

Every row recovered the midpoint code and completed both fresh repetitions. Prefill and decode are fresh medians. Replays reuse 261,628 input tokens. The original sampler measured used VRAM. The estimates below subtract the workstation's observed 422 MiB of driver-reserved VRAM. The follow-up measures NVIDIA's free-memory counter directly.

| Fit target and expert policy | Prefill tok/s | Decode tok/s | Fresh seconds | Replay seconds | Free VRAM MiB | Memory floor |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [3,072 MiB, auto](matrix-20261207-fit-3072.md) | 3,228 | 82.7 | 82.21 | 0.96 | ~1,363 | Crossed |
| [2,816 MiB, auto](matrix-20261207-fit-2816.md) | 3,499 | 88.0 | 75.65 | 0.94 | ~1,124 | Crossed |
| [2,816 MiB, 384 MiB cache](matrix-20261207-fit-2816-cache-384.md) | 4,241 | 86.2 | 62.58 | 0.92 | ~1,074 | Crossed |
| [2,816 MiB, 384 MiB cache, 50% CPU misses](matrix-20261207-fit-2816-cache-cpu-miss.md) | 2,453 | 72.9 | 107.96 | 1.03 | ~916 | Crossed |

The bounded cache reduced fresh wall time by 17.3% at the tested fit target while further reducing free VRAM. Routing half its misses to CPU then increased fresh wall time by 72.5% relative to the same cache with GPU uploads for misses. Fresh processing dominates latency on this workload. Replaying an unchanged prefix has a substantially larger effect than changing decode speed.

## Studio profiles screened at 16K

These requests ran with a 256K slot already allocated and forced 256 output tokens. The table shows the initial screen under its original desktop load. A load-only failure means inference never ran for that setting.

| Profile | Fresh seconds | Prefill tok/s | Decode tok/s | Free VRAM MiB | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| [2,560 MiB control](matrix-20261207-control.md) | 5.82 | 4,798 | 108.9 | ~1,032 | Crossed during prompt |
| [2,560 MiB, 384 MiB expert cache](matrix-20261207-cache-384.md) | — | — | — | — | Crossed at load |
| [Q8 KV](matrix-20261207-kv-q8.md) | — | — | — | — | Crossed at load |
| [F16 KV, Flash Attention on](matrix-20261207-kv-f16.md) | 15.54 | 1,363 | 73.5 | ~875 | Crossed during prompt |
| [F16 KV, Flash Attention off](matrix-20261207-kv-f16-no-flash.md) | 38.89 | 557 | 29.3 | ~671 | Crossed during prompt |
| [Logical batch 2,048](matrix-20261207-batch-2048.md) | — | — | — | — | Crossed at load |
| [Microbatch 1,024](matrix-20261207-microbatch-1024.md) | 6.07 | 5,150 | 91.2 | ~993 | Crossed during prompt |
| [MTP depth two](matrix-20261207-mtp-2.md) and [depth four](matrix-20261207-mtp-4.md) | — | — | — | — | Crossed at load |
| [Six static CPU expert layers](matrix-20261207-cpu-experts-6.md) | 9.27 | 2,649 | 85.1 | ~1,097 | Crossed during prompt |

Fitting takes place at model load. GPU usage can change afterward, and a fit target specifies an allocation reserve at load. Real free memory during a request also reflects driver and desktop use. The previous day's probe at 2,560 MiB corresponds to about 1,254 MiB free if the observed driver reservation applied.

Host commit was a separate limit. During one Studio cache trial, Windows reported about 2.4 GiB remaining against its commit limit while it still had about 16.3 GiB of available physical RAM. Strata also logged a startup warning about low commit headroom in an earlier run. No part of the study ran the two full-size engines concurrently.

## Studio follow-up with direct free-memory sampling

The [4,352 MiB control](matrix-headroom-20261207-control.md) processed the full 261,632-token prompt twice with a median fresh time of 115.62 s, 2,289 prefill tok/s, 73.0 output tok/s, and 2,535 MiB free at peak. Identical replay took 1.14 s. This is a verified 256K Studio profile with a directly measured desktop margin. The [routing comparison](approximate-routing.md) scored a faster prefill shortcut against the baseline and found worse constraint adherence.

The [3,840 MiB profile](matrix-headroom-20261207-fit-3840.md) brought median fresh time down to 100.41 s, with 2,633 prefill tok/s and 78.8 output tok/s. Both runs passed retrieval. The sampled free minimum was 2,111 MiB. Identical replay took 0.95 s.

The [4,352 MiB fit with a 256 MiB cache](matrix-headroom-20261207-cache-256.md) took 84.95 s and left 2,213 MiB free. It improved median full-context wall time by 26.5% versus the same fit without caching. Fresh prefill reached 3,116 tok/s and decode 76.1 tok/s. The [matched reasoning check](matrix-headroom-20261207-cache-256-16k-quality.md) tied the no-cache control at 3/9, with identical pass/fail fields. This profile was saved on the five Qwen4 model override keys.

After unloading the experimental profile, a new call to the public Studio alias loaded the saved 256K slot, reported the 4,352 MiB fit and 256 MiB expert cache, returned `42`, and correctly identified the red and blue halves of a PNG. A separate near-256K run on that cold-loaded alias took 112.07 s, recovered the native verification code, and left 2,265 MiB directly measured free. Replay took 1.14 s.

### 16K settings at a matched 4,352 MiB fit target

All rows reserved one 256K slot. The 16K workload forced 256 output tokens. Equal fit targets let the same placement policy choose new offload layouts as KV or workspace changes. The result is the performance of each usable setting, including its effect on placement.

| Variant | Fresh seconds | Prefill tok/s | Decode tok/s | Free VRAM MiB |
| --- | ---: | ---: | ---: | ---: |
| [Q4 KV control](matrix-headroom-20261207-control.md) | 10.60 | 2,288 | 77.7 | 2,621 |
| [256 MiB expert cache](matrix-headroom-20261207-cache-256.md) | 7.15 | 3,779 | 91.5 | 2,234 |
| [Q8 KV](matrix-headroom-20261207-kv-q8.md) | 12.45 | 1,756 | 82.4 | 2,330 |
| [F16 KV](matrix-headroom-20261207-kv-f16.md) | 16.55 | 1,270 | 70.5 | 2,360 |
| [F16 KV, Flash Attention off](matrix-headroom-20261207-kv-f16-no-flash.md) | 32.74 | 620 | 43.1 | 2,306 |
| [Logical batch 2,048](matrix-headroom-20261207-batch-2048.md) | 10.03 | 2,479 | 75.0 | 2,161 |
| [Microbatch 1,024](matrix-headroom-20261207-microbatch-1024.md) | 8.45 | 3,212 | 76.7 | 2,145 |
| [MTP depth two](matrix-headroom-20261207-mtp-2.md) | 13.14 | 1,512 | 112.3 | 2,250 |
| [MTP depth four](matrix-headroom-20261207-mtp-4.md) | 12.23 | 1,682 | 105.3 | 2,312 |

Q8 and F16 both tied the Q4 control on the three-task quality screen. Q8 changed allocation details in the generated text, and none of these KV configurations got the stock balance correct. Turning Flash Attention off with F16 nearly doubled fresh latency with no improvement on the spot check. The sample does not establish precision equivalence or a quality gain from increasing KV precision.

Doubling the microbatch increased the screened prefill rate about 40% and reduced wall time by about 20%. Doubling the logical batch alone reduced wall time about 5%. Neither variant was tested at full 256K. The saved cache profile has a full-length result at the default batch settings.

MTP depth two accepted 327 of 364 proposals across its fresh trials. Depth four accepted 362 of 584. Relative to the control, depth two increased decode by about 45% and fresh latency by 24%. Depth four increased decode by 36% and fresh latency by 15%. The depth-two quality fixture dropped from 3/9 to 1/9. Depth four tied the control. These are results for the tested 16K workload with a 256K allocation. [Inspected answers](quality.md)
