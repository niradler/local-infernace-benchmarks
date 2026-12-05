# Tune Unsloth Studio for Qwen4 at 256K

This workstation example uses the llama-server engine **managed by Studio** to serve Qwen4-35B-A3B. On the reference RTX 4090, Studio held a 262,144-token slot and delivered near-capacity prefill at **3,223 tok/s**, compared with **3,226 tok/s** for the direct launcher. [Benchmark results](../results/2026-12-05-qwen4-4090.md#tuned-studio-managed-runtime)

## Set up the model

1. Install Unsloth Studio with a CUDA llama.cpp build that supports Qwen4. The reference run used Studio `2026.12.3` and llama.cpp build `12966`, commit `8c5da94e7`. Use the corresponding platform installer and verify the effective build in Studio's runtime log. [Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4)
2. Download and verify both Unsloth `UD-IQ4_XS` shards at revision `93903a4`. Keep them in the same directory and select the **first** shard as the model. [Checkpoint download instructions](qwen4-4090.md#get-both-model-shards)
3. Start Studio on loopback and complete first-run owner sign-in. Free the GPU from any other large model before loading Qwen4. The Studio-managed and direct profiles use separate processes and were tested sequentially.

```powershell
unsloth studio -H 127.0.0.1 -p 8888 --no-cloudflare --no-secure --parallel 1
```

## Apply the 256K preset

The [preset](../examples/workstation-4090/studio-qwen4-256k.json) is the request body for Studio's model-load API, with the checkpoint path supplied at runtime. Use it from the repository root in PowerShell 7. The sign-in prompt reads the password without displaying it, and the bearer token stays in the shell process. [Studio load request schema](https://github.com/unslothai/unsloth/blob/main/studio/backend/models/inference.py)

```powershell
$studio = 'http://127.0.0.1:8888'
$modelDir = Join-Path $HOME 'models/Qwen4-35B-A3B-GGUF'  # Use the directory from your download.
$shard = Join-Path $modelDir 'UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf'
$profile = Get-Content -Raw -LiteralPath examples/workstation-4090/studio-qwen4-256k.json |
    ConvertFrom-Json -AsHashtable
$profile.model_path = (Resolve-Path -LiteralPath $shard -ErrorAction Stop).Path

$username = Read-Host 'Studio owner username'
$password = Read-Host 'Studio owner password' -AsSecureString
try {
    $login = Invoke-RestMethod "$studio/api/auth/login" -Method Post -ContentType 'application/json' -NoProxy -MaximumRedirection 0 -TimeoutSec 15 -Body (@{
        username = $username
        password = ConvertFrom-SecureString $password -AsPlainText
    } | ConvertTo-Json)
    if ($login.must_change_password) { throw 'Complete first-run password setup in Studio before loading the preset.' }
    $headers = @{ Authorization = "Bearer $($login.access_token)" }
    $load = Invoke-RestMethod "$studio/api/inference/load" -Method Post -Headers $headers -ContentType 'application/json' -NoProxy -MaximumRedirection 0 -TimeoutSec 240 -Body ($profile | ConvertTo-Json -Depth 8)
    if ($load._deferred_error -or $load.error) { throw 'Studio reported a model load failure. Check the Studio server log.' }
    (Invoke-RestMethod "$studio/v1/models" -Headers $headers -NoProxy -MaximumRedirection 0 -TimeoutSec 10).data | Select-Object id
} finally {
    $password = $login = $headers = $null
}
```

For a manual Studio configuration, use the model's settings for the context, GPU placement, batches, KV cache, loading mode, vision and speculation. Where the build exposes an **Extra llama-server arguments** control, set `--flash-attn on --lazy-mode on -ot per_layer_token_embd=CPU` there. The placement and sizing fields belong in Studio's model settings. [Unsloth argument forwarding](https://github.com/unslothai/unsloth/issues/7525)

If an OpenAI-compatible client asks Studio to switch models automatically, save the same settings for the **model ID the client sends**. In the tested Studio build, the file path used by the manual load and the catalog ID used by the client had separate saved profiles. Turn on model switching by request and verify the effective context and CPU expert layers after a fresh client-triggered load. A successful short answer alone does not verify those settings.

## What changed

| Setting | Value in the verified run | Why we chose it |
| --- | --- | --- |
| Context and scheduling | 262,144 tokens, one slot | Reserve the context for a single workstation chat or agent |
| GPU placement | Manual, 999 GPU layers, four MoE expert layers on CPU | Keep the model's main compute on CUDA and leave VRAM headroom |
| KV and batching | K and V both `q4_0`, batch 1,024, microbatch 512 | Balance cache footprint and prefill; the tested CUDA build warned that mixed q8/q4 KV used a slower conversion path |
| Engram and attention | mmap, lazy Engram on CPU, Flash Attention on | Read Engram rows on demand and use the CUDA attention path |
| Extra model work | Vision and MTP off | Match the text-only direct profile and leave memory for context |

The settings were tested together. Studio's manual mode pins GPU layer placement, while the direct launcher uses automatic fit with the same context floor. Effective child flags and slot size were checked after loading.

## Verify the result

1. In Studio, send a chat request to the loaded model. The reference run completed a chat request through Studio's API.
2. Inspect the Studio server log for the launched llama-server port and its `--api-key-file` path. Keep the raw log and credential file local. Verify that the child reports a 262,144-token slot.
3. Run the same native context workload used for the direct comparison. From the repository root, substitute the actual child port and read its generated key from the local file.

```powershell
$port = [int](Read-Host 'Studio llama-server child port')
$keyFile = Read-Host 'Path to the local llama-server API key file'
$child = "http://127.0.0.1:$port"
$previousKey = $env:BENCH_API_KEY
try {
    $env:BENCH_API_KEY = (Get-Content -Raw -LiteralPath $keyFile -ErrorAction Stop).Trim()
    $childHeaders = @{ Authorization = "Bearer $env:BENCH_API_KEY" }
    $model = (Invoke-RestMethod "$child/v1/models" -Headers $childHeaders -NoProxy -MaximumRedirection 0 -TimeoutSec 10).data[0].id
    python scripts/benchmark.py llama context --host $child --model $model --version 12966 --context 262144 --repeat 1 --settings 'Studio-managed UD-IQ4_XS; q4_0 KV; 4 CPU expert layers; lazy mmap; b1024/512; MTP off' --output results/raw/studio-qwen4-context.json
} finally {
    $env:BENCH_API_KEY = $previousKey
    $childHeaders = $null
}
```

The reference probe processed **261,632 prompt tokens**, generated 64 tokens without truncation, and retrieved the midpoint code. On replay, it reused 261,628 prompt tokens. Both profiles used the same checkpoint and native probe, with one sample per profile. This comparison measures inference in the Studio-owned runtime. The earlier 27B results used different request formats and are a separate benchmark. [Qwen4 measurements](../results/2026-12-05-qwen4-4090.md#tuned-studio-managed-runtime) · [Earlier 27B comparison](../results/2026-12-05-parity-and-optimization.md)
