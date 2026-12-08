# Dense metadata graph and layer-at-a-time execution

This test answers the dense feasibility portion of H1 and the logical-residency portion of H2. It ran Qwen2.5-0.5B revision `060db6499f32faf8b98477b0a26969ef7d8b9987` in Transformers on the workstation CPU. The BF16 safetensors file matched the published SHA-256 `88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342`. Both execution paths used FP32 weights and eager attention arithmetic. [Reference checkpoint](https://huggingface.co/Qwen/Qwen2.5-0.5B/tree/060db6499f32faf8b98477b0a26969ef7d8b9987)

The graph compiler created an empty model on the `meta` device and checked the safetensors shapes for each node's named dependencies. The executor materialized the embedding, 24 decoder blocks, and normalization one at a time, then read the tied embedding again for the output projection. The full-resident path called the standard Transformers model with the same two fixed eight-token sequences and KV caching disabled. Both run paths called the same per-layer Transformers kernels.

| Metric | Resident reference | Layer-at-a-time execution |
| --- | ---: | ---: |
| Live parameter bytes | 1,976,131,072 | 544,538,624 peak for one node |
| Forward wall time | 0.150 s | 0.487 s |
| Tested input positions | 16 | 16 |
| Maximum absolute logit difference | Reference | 0.0 |
| Top-token agreement | Reference | 16 of 16 positions |

The staged path reduced logical live parameter bytes by 72.4% and took 3.24× as long in this observation. The resident timer starts after weights are loaded. The staged timer includes materialization because that work occurs during every forward in this design. These are one-pass CPU measurements. The weight count excludes file cache, host allocator pages, activations and graph metadata. It does not measure RSS or GPU VRAM. The result establishes exact teacher-forced logits in this small dense adapter. Autoregressive decode with persistent KV, Qwen4 MoE routing, and GPU staging require separate validation.
