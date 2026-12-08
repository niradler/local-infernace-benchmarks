# Tune Unsloth Studio for Qwen4 at 256K

## Installed December9 daily setups

On Nir's workstation open [Unsloth Studio](http://127.0.0.1:8888), refresh the model list, and select from **Qwen4 Optimized (local Seppia)**:

| Model | Use |
| --- | --- |
| **Qwen4-Daily-Vision-128K-Seppia** | Regular Qwen4, vision,128K; about200-211tok/s on short prompts |
| **Qwen4-Fast-Text-32K-MTP-Seppia** | Text/code,32K, native MTP; medians287-329tok/s |
| **Qwen4-Long-Text-256K-Seppia** | Text,256K, Seal2 KV; full-context latency is separate from decode |

**Thinking defaults on for all optimized presets; explicit off is respected**: daily/fast scored8/9 checked fields with it, compared with3/9 and6/9 without it. The closing-balance error remains; these are small screens, not perfect accuracy. The regular daily preset uses BF16 vision because the default quantized vision path misread the fixture.

Aliases `qwen4`, `qwen4-fast-text-32k`, `qwen4-long-context-256k` target this connection. Prior native aliases have `-native` appended and their local model folders remain. The optional **Qwen4 Uncensored (AD-IQ4_XS)** is separate. All model bytes now reside under `C:/Models`; `G:/Projects/ml/models` is a compatibility junction.

One lazy Seppia worker serves the optimized presets and unloads120-180seconds after inactivity. If its small gateway is restarted, run `python -X utf8 .claude/scripts/start_fast_gateway.py` from `G:/Projects/local-infernace-benchmarks`. No OS login task was installed. A first request includes cold load; subsequent short responses are the reported speed. Wait for unload before using native fallback/anotherGPU app.

[Measured comparison, accuracy limits, raw receipts and cleanup](../results/2026-12-09-daily-setups.md). The remainder documents the retained native256K setup.


This workstation example uses the llama-server engine **managed by Studio** to serve Qwen4-35B-A3B. On the reference RTX 4090, Studio held a 262,144-token slot and delivered near-capacity prefill at **3,223 tok/s**, compared with **3,226 tok/s** for the direct launcher. [Benchmark results](../results/2026-12-05-qwen4-4090.md#tuned-studio-managed-runtime)

## Desktop profile with a VRAM reserve

For Studio 2026.12.3 with llama.cpp CUDA build 13019, use the [balanced 256K preset](../examples/workstation-4090/studio-qwen4-256k-balanced.json) with the load command below. Put the model's matching vision projector beside the shards. The preset uses one 262,144-token slot, a 4,352 MiB load-time fit target, and a 256 MiB GPU expert cache. `--lazy-mode on` lets this build identify and lazily read the Engram tensor. An explicit `-ot per_layer_token_embd=CPU` prevented this build from fitting automatic MoE placement. Check the backend log for successful fitting and lazy Engram loading after a runtime change.

The tuned 256 MiB cache profile processed 261,632 prompt tokens plus 64 output tokens in 84.95 s median across two runs. Replay took 0.99 s and reused 261,628 tokens. NVIDIA's free-memory counter stayed at or above 2,213 MiB. The same 4,352 MiB fit target with no expert cache took 115.62 s and left 2,535 MiB free. The fitter applies its target at load. Verify actual headroom with a full prompt after changing the profile. [RTX 4090 measurements](../results/2026-12-07-qwen4-optimization/comparison.md)

The earlier 2,560 MiB fit and 384 MiB expert-cache profile reduced median wall time from 67.51 to 59.90 s. The approximately 999 MiB minimum after accounting for driver-reserved memory crossed the 1,536 MiB floor. [Studio and Strata comparison](methodology.md#studio-and-strata)

## Set up the model

1. Install Unsloth Studio with a CUDA llama.cpp build that supports Qwen4. The reference run used Studio `2026.12.3` and llama.cpp build `12966`, commit `8c5da94e7`. Use the corresponding platform installer and verify the effective build in Studio's runtime log. [Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4)
2. Download and verify both Unsloth `UD-IQ4_XS` shards at revision `93903a4`. Keep them in the same directory and select the **first** shard as the model. [Checkpoint download instructions](qwen4-4090.md#get-both-model-shards)
3. Start Studio on loopback and complete first-run owner sign-in. Free the GPU from any other large model before loading Qwen4. The Studio-managed and direct profiles use separate processes and were tested sequentially.

```powershell
unsloth studio -H 127.0.0.1 -p 8888 --no-cloudflare --no-secure --parallel 1
```

## Apply the 256K preset

The [balanced preset](../examples/workstation-4090/studio-qwen4-256k-balanced.json) is the request body for Studio's model-load API, with the checkpoint path supplied at runtime. Use it from the repository root in PowerShell 7. The sign-in prompt reads the password without displaying it, and the bearer token stays in the shell process. [Studio load request schema](https://github.com/unslothai/unsloth/blob/main/studio/backend/models/inference.py)

```powershell
$studio = 'http://127.0.0.1:8888'
$modelDir = Join-Path $HOME 'models/Qwen4-35B-A3B-GGUF'  # Use the directory from your download.
$shard = Join-Path $modelDir 'UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf'
$profile = Get-Content -Raw -LiteralPath examples/workstation-4090/studio-qwen4-256k-balanced.json |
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

To enter the balanced settings in Studio, select automatic GPU placement, one 262,144-token slot, q4_0 KV, 1,024/512 batches, mmap, vision enabled and speculation off. Set **Extra llama-server arguments** to `--flash-attn on --lazy-mode on --fit-target 4352 --fit-ctx 262144 --moe-cache-mib 256`. [Unsloth argument forwarding](https://github.com/unslothai/unsloth/issues/7525)

If an OpenAI-compatible client asks Studio to switch models automatically, save the settings for the **model ID the client sends**. The file path and catalog ID can resolve to separate saved profiles. Enable model switching by request and verify the effective context, fit flags and vision on a fresh client-triggered load.

## Earlier text-only control

| Setting | Value in the verified run | Why we chose it |
| --- | --- | --- |
| Context and scheduling | 262,144 tokens, one slot | Reserve the context for a single workstation chat or agent |
| GPU placement | Manual, 999 GPU layers, four MoE expert layers on CPU | Keep the model's main compute on CUDA and leave VRAM headroom |
| KV and batching | K and V both `q4_0`, batch 1,024, microbatch 512 | Balance cache footprint and prefill. The tested CUDA build warned that mixed q8/q4 KV used a slower conversion path |
| Engram and attention | mmap, lazy Engram on CPU, Flash Attention on | Read Engram rows on demand and use the CUDA attention path |
| Extra model work | Vision and MTP off | Match the text-only direct profile and leave memory for context |

The older [manual preset](../examples/workstation-4090/studio-qwen4-256k.json) pins GPU placement. The direct launcher used automatic fit with the same context floor. Both were tested with effective child flags and slot size checked after loading.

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
    python scripts/benchmark.py llama context --host $child --model $model --version 13019 --context 262144 --repeat 2 --settings 'Studio UD-IQ4_XS, q4_0 KV, 4352 MiB fit, 256 MiB expert cache, vision on, MTP off' --output results/raw/studio-qwen4-context.json
} finally {
    $env:BENCH_API_KEY = $previousKey
    $childHeaders = $null
}
```

The reference probe processed **261,632 prompt tokens**, generated 64 tokens without truncation, and retrieved the midpoint code. On replay, it reused 261,628 prompt tokens. Both profiles used the same checkpoint and native probe, with one sample per profile. This comparison measures inference in the Studio-owned runtime. The earlier 27B results used different request formats and are a separate benchmark. [Qwen4 measurements](../results/2026-12-05-qwen4-4090.md#tuned-studio-managed-runtime) · [Earlier 27B comparison](../results/2026-12-05-parity-and-optimization.md)


## Verified uncensored alternative (December 8)

The Studio alias `qwen4-uncensored` now resolves to
`AtomicChat-Qwen4-35B-A3B-Uncensored-GGUF/Qwen4 Uncensored (AD-IQ4_XS)`.
It is a separate installed model, selected from the Hugging Face Qwen4 uncensored
GGUF results sorted by likes (1,596 at lookup time). Likes measure popularity,
not quality. The pinned revision is `95e7771c7eddf10c46201b6f425bf03d353b175c`;
license Apache-2.0. All five downloaded assets passed their published digest/size
checks; only model, projector, license and documentation assets were installed.
No remote Python model code was executed.

Use the alias in the existing Studio model selector or as the `model` field on
its authenticated OpenAI-compatible API at `http://127.0.0.1:8888/v1`.
The credentials remain in the existing local client configuration.
The installed files occupy 36.33 GB under
`C:/Models/local-inference/AtomicChat-Qwen4-35B-A3B-Uncensored-GGUF/Qwen4 Uncensored (AD-IQ4_XS)`;
`installation-manifest.json` records exact hashes and provenance.

The tested profile uses one 262,144-token slot, Q4 K/V, batch/microbatch1024/512,
lazy mmap, Flash Attention, 4,352 MiB fit target, 256 MiB expert cache, speculation
off and the F16 vision projector. Three fresh/replay pairs at 261,632 input and64
output tokens passed exact accounting, no truncation, marker and memory gates.
Fresh median was107.684 s; replay1.134 s. Thinking-on quality was8/9 fields;
the stock-closing arithmetic error remains. This does not establish superiority
to the base checkpoint or an absolute reasoning pass.

A separate fresh alias load verified effective flags, answered42, returned correct
arguments for two mock tools, and read7429 plus an ellipse from a generated image.
Minimum free VRAM was2,903 MiB and minimum Windows commit headroom13,019 MiB.
All owned model processes unloaded, their port closed, and the original120-second
idle policy was restored. The alias loads on demand.

Studio's inline alias `load_settings` can bypass the full saved model profile.
The working alias therefore stores the name mapping only; the complete qualified
profile is saved for both the alias and its canonical catalog ID. The first
incorrect effective-settings attempt is retained, followed by the successful
fresh-load assertions. Evidence: `results/raw/studio-methods-20261208-193602` and
`results/raw/uncensored-setup-20261208-194954/setup.json`.
