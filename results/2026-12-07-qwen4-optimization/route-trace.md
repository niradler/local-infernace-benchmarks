# Qwen4 router trace and policy replay

We ran the original eight-expert Qwen4 router with a 512 MiB runtime expert cache. Six requests covered code, Hebrew translation, math, customer support, graph algorithms, and science explanation. Each ran 96 generated tokens with a fixed seed. The first three requests trained static rankings, co-activation groups and the transition predictor. The other three formed the held-out set.

The first launch lacked Studio's CUDA 13 library directory and detected no devices. Prepending the installed PyTorch CUDA library directory restored CUDA detection. The trace records included a startup graph probe and multiple prefill chunks per request. The analysis used the native timing token counts to reconcile those chunks. Thirty-nine layers matched all six request boundaries. One layer with a different lookup cadence was excluded.

## Coverage and eviction

| Cache as share of each layer | Frozen decode frequency | Online LFU | LRU | Offline next-use oracle | Generic prefill placement | Prefill-trained placement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10% | 23.4% | 46.8% | 65.8% | 79.2% | 23.7% | 51.6% |
| 20% | 37.3% | 67.1% | 79.7% | 87.5% | 40.0% | 68.7% |
| 30% | 47.7% | 78.4% | 85.6% | 90.3% | 52.1% | 78.4% |
| 40% | 57.2% | 85.4% | 88.6% | 91.4% | 62.3% | 85.0% |
| 60% | 72.9% | 91.3% | 91.3% | 92.0% | 78.7% | 90.4% |
| 80% | 86.3% | 92.0% | 92.0% | 92.0% | 90.1% | 95.4% |
| 100% | 100% | 92.0% | 92.0% | 92.0% | 100% | 100% |

Coverage is weighted by routed expert bytes. Replay assumes fixed per-layer capacity and equal-sized entries within each layer. The static rankings start resident and use expert ID to fill remaining slots after all observed training experts. The online policies and oracle start empty, so they include compulsory misses even at 100% capacity. A small static residency set fell well short of the 90% target, which LRU reached at 60%. At 30%, the offline oracle reduced misses from 14.4% to 9.7%, an estimated opportunity of about one-third fewer misses for that cold-demand replay. The oracle sees future accesses. Live GPU speedup remains unmeasured.

## Locality, scheduling, and layout

| Measurement | Result | Scope |
| --- | --- | --- |
| Same-layer top-eight reuse | 44.0% from the previous token, 27.0% with shuffled token order, 11.2% from frozen frequency top eight | Tests adjacent-token locality on held-out decode |
| Request distribution distance | 0.413 within requests and 0.815 between requests | Total variation between held-out half-requests, averaged across layers |
| Next-layer prediction | 18.8% recall from trained expert transitions, 11.4% from fixed frequency | Useful signal, low recall at equal eight-expert prediction width. Timing and late prefetch costs remain unmeasured |
| Co-activation layout | 76,362 simulated four-expert page accesses versus 85,246 in expert-ID order, down 10.4% | A page-access model with no measured I/O wait or read amplification |
| Expert affinity scheduling | 20,283 replay misses versus 20,361 round robin, down 0.38%. Maximum dispatch gap grew from three to five steps | Per-layer 30% LRU. A small miss reduction paired with worse dispatch fairness |
| Frozen cold-start placement | 50.2% hit coverage at 30% and 59.0% at 40%, against cold LRU at 64.5% on the first 16 decode steps | Keeping a frozen training profile underperformed adapting within each held-out request |
| Ideal selected slice bytes | Routing selected 8 of 256 experts per layer, 3.125% of full-layer expert bytes | Logical volume before aligned reads, cache hits, or transfer overhead |

These are route traces from the real GGUF runtime followed by offline replays. The corpus has three held-out prompts and no repeated family-level trials. The comparison cannot estimate a p95 or generalization across long inputs, languages, or concurrent live serving.

Raw workstation records are `results/raw/qwen4-research-20261207-cuda.trace`, its same-name timing JSON and engine log, and `results/raw/qwen4-research-20261207-route-budgets-filled.json`.
