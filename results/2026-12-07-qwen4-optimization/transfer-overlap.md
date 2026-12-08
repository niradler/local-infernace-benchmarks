# CUDA transfer and compute overlap

An isolated PyTorch CUDA test copied twelve pinned 2,048 × 2,048 FP16 weight blocks from host to the RTX 4090 and multiplied each block by a fixed activation. Both schedules uploaded 96 MiB per pass. One stream serialized copies and matrix multiplications. The second configuration used a separate copy stream and two reusable buffers, with CUDA events protecting the copy and compute dependencies.

| Activation rows | Serialized median | Pipelined median | Effect |
| ---: | ---: | ---: | --- |
| 1 | 5.25 ms | 4.71 ms | 10% lower latency |
| 64 | 4.79 ms | 4.81 ms | Similar |
| 512 | 5.06 ms | 4.29 ms | 15% lower latency |

Twelve paired repeats alternated the trial order. Output tensors matched bit-for-bit between schedules at all sizes. This experiment measures a CUDA pipeline on the target hardware. It does not measure Strata's overlap contribution or reproduce Qwen4's quantized expert kernels. The raw timing samples are in `results/raw/qwen4-research-20261207-transfer-overlap.json`.
