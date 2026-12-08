# Model cache retention, downloads and tuning

## Inventory existing weights first

Run the read-only inventory before downloading a replacement or adding a new scan root. It groups hard-linked files and reports physical bytes and known weight paths. It skips linked directories. A Hugging Face snapshot link can contribute a named weight when its target exists inside the scanned root. The report lists files rather than declaring complete or loadable checkpoints.

```powershell
python scripts/inventory_local_models.py 'G:/Projects/ml/models' "$HOME/.cache/huggingface/hub"
```

Review the file format and companion files for each workflow. Use the existing GGUF files from Studio's chat catalog. For a local diffusion checkpoint, Studio's image load request can point to the diffusion transformer, text encoder, and VAE in place. Compare its download plan with those three paths before loading. For speech, confirm the engine accepts the exact checkpoint format before changing a client or downloading a replacement. Save machine-specific inventory JSON under `results/raw`.

## Retain selected Unsloth Studio downloads

Use the retention helper for re-downloadable models in a Studio-managed Hugging Face cache. It previews exact repository IDs with no cached file access or modification in 90 days. Manually imported GGUF files and repositories omitted from the command are outside its scope. A whole selected repository is eligible at once when all its cached files are old. Use explicit IDs for downloads you are willing to fetch again.

```console
python -m pip install huggingface_hub
python -m scripts.studio_cache_retention --cache "<Studio Hugging Face cache directory>" --repo "<organization/model>"
```

After reviewing the preview, schedule the same command daily with `--apply --access-times-enabled` and provide a Studio owner API key through the job's `STUDIO_RETENTION_API_KEY` environment. Keep the credential out of job arguments and logs. The helper calls Studio's guarded deletion endpoint on loopback, targeting the selected cache root. Studio can refuse to remove a loaded or downloading checkpoint. File access is a conservative estimate of model use and depends on the filesystem updating access times. Use preview mode on filesystems where that signal is unavailable. [Hugging Face cache timestamps](https://huggingface.co/docs/huggingface_hub/package_reference/cache)

## Optional managed gateway

The workstation gateway serves registered GGUF models over loopback using a llama-server process it owns. Studio can use it as a Custom connection, and OpenAI-compatible clients can call it directly. The gateway uses its own cache alongside the existing Studio, Ollama and Hugging Face stores.

| Feature | How it works |
| --- | --- |
| Download on first inference | An authenticated request for a registered ID fetches the missing shards, verifies bytes and SHA-256, starts llama-server, and completes the same request. |
| Re-download after eviction | The alias still appears in `/v1/models`. The next inference restores the same pinned checkpoint. |
| Automatic 90-day cleanup | Enable eviction when starting the gateway. It checks age once a minute and evicts stale managed files after the runtime has released them. |
| Empirical auto-tuning | Run `tune` to benchmark each registered profile on the actual hardware. The gateway uses the saved winner on the same runtime, GPU fingerprint and registry settings. |

## Start the gateway

The [workstation registry](../examples/workstation-4090/model-registry.json) includes Qwen4 `UD-IQ4_XS` at 256K in balanced and faster profiles. The cache directory needs room for about 32 GB for both shards. Start from the repository root with Python 3.11+ and a compatible independent [llama-server build](qwen4-4090.md#start-and-verify-the-server). Release GPU resources from other large models before using this gateway with Qwen4.

```powershell
$registry = 'examples/workstation-4090/model-registry.json'
$cache = Read-Host 'Dedicated empty cache directory on a local SSD'
$llama = Read-Host 'Path to llama-server.exe'
$torch = Join-Path $HOME '.unsloth\studio\unsloth_studio\Lib\site-packages\torch\lib'
if (Test-Path -LiteralPath $torch) { $env:PATH = "$torch;$env:PATH" }
$key = Read-Host 'Workstation bearer key (24 or more random characters)' -AsSecureString
$env:WORKSTATION_API_KEY = ConvertFrom-SecureString $key -AsPlainText
python -m scripts.workstation_gateway --registry $registry --cache $cache serve --llama-server $llama
```

In Unsloth Studio, add a **Custom** connection with base URL `http://127.0.0.1:8090/v1`, the workstation bearer key and model `qwen4-iq4-xs`. This endpoint supports chat completions, chat streaming, and embeddings for registered embedding models. Model listing performs discovery without starting a download. A first inference may need a longer client timeout while the model downloads and loads. If the client times out, retry the same alias after preparation.

To add a checkpoint, copy a registry entry and set its public Hugging Face repo, pinned revision, file sizes, file SHA-256 values and GGUF entrypoint. Register every model shard. Choose `workload: "embed"` for an embedding-only GGUF with mean pooling. Set `pinned: true` for any cache entry you want to keep. The current gateway runs one model process and one inference request at a time.

## Tune one model

With the gateway stopped, run:

```powershell
python -m scripts.workstation_gateway --registry $registry --cache $cache tune --llama-server $llama --model qwen4-iq4-xs --repeat 3 --max-vram-mib 23000
```

For chat, the tuner uses the same exact-token near-capacity probe for each profile. It checks for truncation and midpoint retrieval, ranks the profiles by median fresh request time, and records replay latency and sampled VRAM. The optional VRAM limit uses peak device-wide NVIDIA samples. For embeddings, it compares fixed-size batches and checks cosine ordering. A failed profile stays in the report. If no profile passes, the current saved choice stays in place, or the registry default applies on a fresh cache. Use `--prompt-tokens` to tune for a smaller measured chat workload.

## Enable and inspect retention

Add `--enable-eviction` to `serve` for automatic cleanup after **90 days** of inactivity. An idle runtime releases its model after ten minutes by default. Active or pinned entries are protected. Retention uses the gateway's own last-use timestamps.

Stop the gateway before running the offline preview.

```powershell
python -m scripts.workstation_gateway --registry $registry --cache $cache prune
```

The preview reports eligible registered files and their size. Adding `--apply` performs the eviction inside this cache. Both modes only consider registered checkpoints in the dedicated cache. The gateway has no access path to evict weights from existing model stores. Its state and operating logs stay in the cache directory.

## Verification

The lifecycle passed an end-to-end smoke test against the installed llama-server using a disposable 1.19 MB CPU GGUF. The first inference downloaded and served it, the retention task evicted it after an aged timestamp and idle unload, and the next inference re-downloaded and served it. [Tiny GGUF used for the smoke test](https://huggingface.co/ggml-org/models-moved/blob/96f460f9c1e2ca43d0adc1c682b832525a2c0ea3/tinyllamas/stories260K.gguf)

The tuner also measured two CPU profiles for the same Nomic F16 GGUF. Both passed the cosine check, and batch 512 won at **0.276 s** median wall time versus **0.291 s** for batch 256. That is a smoke test of profile selection. The larger Qwen4 tuning sweep remains separate. Automated tests also cover authentication, streaming, pinned models, and the exclusive cache lock.


## December8 native Ubuntu resource check

The new read-only command distinguishes the selected running distro and its own
Docker endpoint:

```powershell
python scripts/resource_snapshot.py --include-wsl --wsl-distro Ubuntu --output results/raw/resources-ubuntu.json
```

It checks `wsl --list --running` before guest access, never starts a stopped distro,
and pins native Docker to `unix:///var/run/docker.sock` with inherited Docker host
and context removed for that subprocess. It does not start Docker Desktop.
If WSL is unavailable it records that limitation rather than crashing.

At20:02UTC, Ubuntu's host VM working set was1.44GiB and private allocation2.00GiB;
guest file cache was about200MiB, swap unused, and no containers were running.
The earlier13GiB observation was therefore not a fixed container allocation.
Host VM allocation, guest cached/free pages and container cgroups are different
counters and reclaim at different times. Targeted `posix_fadvise(DONTNEED)` was
applied only to this study's staged model copies after syncing them; Windows VM
commit recovered asynchronously. No WSL shutdown, global cache flush or Docker
prune was used. Raw snapshot: `results/raw/resource-ubuntu-20261208-during-conversion.json`.

## Seppia worker and Studio presets (December9)

`serve --seppia PATH` selects Seppia instead of `--llama-server`; the arguments are mutually exclusive. Use [the pinned Seppia registry](../examples/workstation-4090/seppia-registry.json). Profiles specify FP8/Seal2 KV, drafter none/MTP, GPU/host budgets, and an optional pinned vision projector. Vision uses BF16 explicitly. A text profile rejects image requests before loading any model. Native llama profiles continue to use their existing KV types.

Both engines use the same single-worker ownership, authentication, cache verification and idle lifecycle. A protected `POST /admin/unload` releases the worker immediately; `/v1/models` advertises each allocated context. Seppia streaming explicitly requests real token usage because Studio's Custom proxy omits that upstream option. The worker's secret is stored in a private temporary directory, never argv; it is overwritten on stop. Inherited credential variables are filtered. Model/cache eviction remains opt-in and pinned entries are retained.

The installed workstation uses loopback8091 and120s idle (maintenance every60s); Studio's encrypted Custom connection points to it. All weights are hardlinks to verifiedC:/Models data. [Daily profile measurements and cleanup](../results/2026-12-09-daily-setups.md).
