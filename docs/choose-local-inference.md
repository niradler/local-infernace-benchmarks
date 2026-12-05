# Choose a local model and runner

Start with the task, the longest prompt you regularly need, and the memory you can spare while other applications are running. Choose a checkpoint that fits with headroom, then compare runners using that checkpoint.

## Find a profile that fits

| Available hardware | First profiles to try | What usually decides the choice |
| --- | --- | --- |
| CPU only or a small GPU | A 1B–4B instruction model, 4-bit weights, 4K context, one request at a time | End-to-end latency and CPU memory bandwidth. Test partial offload if you have a discrete GPU. |
| Discrete GPU with 8–12 GB of VRAM | A 4B–8B model at 4-bit, starting at 4K–8K context | Whether the weights and KV cache fit together. Increase context only after measuring a representative prompt. |
| Discrete GPU with 16–24 GB of VRAM | An 8B–14B model for short requests, or a 4-bit 27B–35B-class model if the files and runtime fit | How much speed you trade for model capability or context. The larger profiles here were tested on a 24 GB card. |
| Unified-memory machine or higher-memory GPU | Size the checkpoint against memory available to the runtime and the model's actual context and concurrency requirements | Measure memory use while generating. Leave space for the OS and other applications. |

These are starting profiles, and individual model architectures can fit very differently. Use the actual GGUF file size or sum of shards as the weight estimate. Add the KV cache for your context and number of concurrent slots, runtime work buffers, and any vision projector or speculative drafter. With MoE models, active parameter count describes compute per token. Total weights still need storage and a placement plan.

Keep a recent task, a difficult task, and a long input as fixtures. For coding, check that the model produces valid tool arguments and follows the tool call with a useful result. For retrieval, use an embedding model and verify that your representative queries rank relevant documents higher. Compare quantizations on these fixtures before trading quality for a smaller file.

## Pick the simplest runner that exposes the controls you need

| Workflow | Start with | Change approach if… |
| --- | --- | --- |
| Download a model and serve it to a local client | [Ollama](https://docs.ollama.com/cli) | You need exact GGUF selection, deeper placement controls, or a native context probe. |
| Select the runtime build and control the launch flags | [llama-server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) | You want an integrated chat and model picker for the same checkpoint. |
| Manage models and chat profiles from a UI | [Unsloth Studio](https://unsloth.ai/docs) | The loaded profile drifts from the one you saved, or you need a lower-level measurement that the Studio API doesn't expose. |

Use your normal client path for the final check. A model that fits in a direct test can still load with different settings through a UI or API switch. When a GGUF requires a specific runtime fork, verify the supported build before downloading the full checkpoint. Inkling 2 Mini's model card, for example, distinguishes the Studio build from the upstream llama.cpp files. [Official Inkling 2 Mini GGUF](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF)

## Compare in the order that matters

1. **Functionality and fit.** Load the model and run a real task. Confirm effective context, GPU placement, and memory headroom after a long prompt.
2. **Interactive performance.** Measure complete request time for typical prompts. If the API exposes native timings, separate prefill from decode. Test a repeated prefix if your client sends shared system prompts or growing conversation history.
3. **Stability.** Repeat the workload. Keep the first request visible and use warm trials to compare sustained performance. Reload using your usual client and confirm the saved settings.
4. **Tradeoffs.** Compare lower context, a smaller quant, different KV precision, or speculation one at a time. Speculation is worth keeping when it improves your prompts at an acceptable memory cost. Batch size and concurrency should reflect your own request patterns.

Run [the benchmark harness](../scripts/README.md) for each configuration and keep the JSON files together. [The methodology](methodology.md) describes what its numbers measure. The [4090 results](../README.md#reference-results) show the format and the limits of a single-machine comparison.
