# Qwen3.8 Flash Next on a 24 GB RTX 4090

Both runtimes used the same two GSQ-RCO IQ3_S GGUF shards on a native SSD. The Studio-owned llama-server was build 12966. The Strata reference used version 0.1.44. [Checkpoint and runtime notes](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF)

## Short chat

Each runtime answered the same prompt with 32 prompt tokens and a 128-token generation budget. These are single measurements of the two configured stacks.

| Runtime | Configured context | Decode, tok/s | Request wall time |
| --- | ---: | ---: | ---: |
| Studio-managed llama-server | 262,144 | 18.55 | 12.245 s |
| Strata | 131,072 | 88.6 | 1.963 s |

Studio used q4_0 KV, static CPU placement for the experts in 35 layers, lazy mmap, and no drafter. Strata used int8 KV, its expert cache, and a depth-four MTP drafter that accepted all 96 drafts in this request. The different context sizes and placement and drafting settings mean the speed difference cannot be attributed to the serving framework alone.

## Near-limit Studio context

The Studio-owned child reported a 262,144-token slot. The fresh 261,632-token probe reached its 720-second HTTP timeout. An identical request with prefix caching resumed from the same slot. It reused **110,080 tokens**, processed **151,552 new tokens**, recovered the midpoint code, and generated **64 tokens** without truncation. The new prefill took **989.29 seconds** and decode ran at **20.67 tok/s**.

This demonstrates capacity and midpoint retrieval across a cached continuation. For a long-context latency target, compare both stages against the [Qwen4 reference profile](2026-12-05-qwen4-4090.md#saved-profile-regression-check).
