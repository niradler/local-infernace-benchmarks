# Inkling 2 Mini on Unsloth Studio

RTX 4090 24 GB on Windows, with Unsloth Studio managing CUDA llama-server build 12966 (commit `8c5da94e7`). The official Unsloth root `UD-Q4_K_M` GGUF (16.61 GB) and `dspark-Inkling-2-Mini-Q8_0.gguf` (0.50 GB) were checked against the revision's SHA-256 values. Use the root files with Studio and check publisher instructions for other builds. [Model card and files](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF/tree/8078d149286eec7193795413b9e0643da6d11fa1)

## Speculative decoding

All profiles used one 32,768-token slot, q8_0 KV cache, Flash Attention, batch and microbatch 2,048/1,024, and 25 of 25 layers on GPU. The drafter was verified in the launched process. Each profile ran two short native chat prompts about writing a tutorial, one about gardening and one about processing CSV files. The runs used temperature 1, top-p 1, top-k disabled and min-p 0, with a limit of 192 generated tokens.

| Profile | Trial 1, tok/s | Trial 2, tok/s | Mean, tok/s | Draft tokens accepted |
| --- | ---: | ---: | ---: | ---: |
| Speculation off | 87.44 | 88.01 | 87.72 | — |
| DSpark depth two | 114.79 | 112.80 | **113.79** | 197 / 367 |
| DSpark depth three | 113.57 | 112.39 | 112.98 | 212 / 502 |

Depth two was about 30% faster than the baseline on these probes. The small difference between depths two and three is within the scale of the two observations. The 192-token limits captured generation including reasoning. These timings measure decode, and coding-agent throughput and output quality require their own tasks.

## Long context

The saved depth-two profile returned the exact midpoint code from a 30,050-token synthetic prompt. Both successful requests stopped after 59 generated tokens. An initial 50-token budget hit the output limit while reasoning, so the successful checks allowed up to 1,024 tokens.

| Request | Wall time | Prefix tokens reused | Result |
| --- | ---: | ---: | --- |
| Fresh prompt | 7.71 s | 0 | Code recovered |
| Same prompt replay | 0.63 s | 30,046 | Code recovered |

Device memory was about 20.6K MiB at the long-request samples. These samples include other GPU use and can miss transient peaks. A fresh request through the OpenAI-compatible Studio endpoint also restored the saved 32K, depth-two profile. This experiment covered text only.
