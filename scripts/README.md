# Scripts

These scripts are the cleaned-up benchmark runners from the first comparison set.

## Scripts

- `bench_ollama.py`
- `bench_llama_server.py`
- `bench_unsloth_studio.py`

## Environment

### Ollama

Optional environment variables:

- `OLLAMA_HOST`
- `OLLAMA_CHAT_MODEL`
- `OLLAMA_EMBED_MODEL`
- `BENCH_CTX`
- `BENCH_BATCH`

Run:

```powershell
py -3 scripts/bench_ollama.py
```

### llama-server

Optional environment variables:

- `LLAMA_SERVER_HOST`

Run:

```powershell
py -3 scripts/bench_llama_server.py
```

### Unsloth Studio

Required environment variables:

- `UNSLOTH_STUDIO_MODEL`

Optional:

- `UNSLOTH_STUDIO_HOST`
- `UNSLOTH_STUDIO_KEY_PATH`

Run:

```powershell
$env:UNSLOTH_STUDIO_MODEL = "C:\path\to\model.gguf"
py -3 scripts/bench_unsloth_studio.py
```

## Output format

The scripts print:

- `PHASE ...`
- `RESULT key value`
- tool-call pass/fail lines

That makes the output easy to save into raw logs and easy to parse later.
