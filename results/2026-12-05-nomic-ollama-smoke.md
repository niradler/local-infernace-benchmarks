# Ollama Nomic Embed Text rerun

RTX 4090, Windows host with Ubuntu WSL and Ollama 0.40.17. The common harness sent batches of 32 strings to `/api/embed` using `nomic-embed-text:latest` in F16. The stored model layer has SHA-256 `970aa74c0a90ef7482477cf803618e776e173c007bf957f635f1015bfcfef0e6`.

| Request | Wall time | Inputs/s | Dimensions |
| --- | ---: | ---: | ---: |
| First | 16.034 s | 2.00 | 768 |
| Repeat 1 | 0.459 s | 69.66 | 768 |
| Repeat 2 | 0.268 s | 119.26 | 768 |

The similar pair scored 0.869 cosine and the unrelated pair scored 0.562 on all three requests. Device VRAM peaked at 2,636 MiB. The first request used an unloaded model; repeat requests reused the loaded model.

The prompt fixture differs from the [initial comparison](2026-12-04-initial-4090-windows.md). A direct llama-server run with this fixture is still open.

## Studio rerun with the same input batches

Studio-managed llama-server build 12966 served the same F16 weight file, verified by SHA-256, on the same RTX 4090. It was loaded explicitly with a 2,048-token context before the first timed request.

| Request | Wall time | Inputs/s | Dimensions |
| --- | ---: | ---: | ---: |
| First after load | 0.281 s | 113.95 | 768 |
| Repeat 1 | 0.106 s | 301.06 | 768 |
| Repeat 2 | 0.064 s | 502.89 | 768 |

The similar and unrelated pairs scored 0.869 and 0.563 cosine in all three trials. Studio led on the two repeated requests in this comparison. The first-request figures reflect different load states, and the runs were sequential across different runtime environments.
