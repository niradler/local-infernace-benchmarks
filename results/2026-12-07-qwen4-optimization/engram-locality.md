# Qwen4 Engram row locality

Studio's running llama.cpp tokenizer supplied token IDs for four synthetic requests, about 3,300–4,000 tokens each. The replay used the local GGUF's multipliers, offsets, table sizes, and EOS token to reproduce the native Engram row-address calculation in `src/models/qwen4exp.cpp`. Each token selected 16 rows. We trained a fixed-frequency cache on the first half of each request and counted hits on the second half. Comparisons used training halves from the three other requests or cold online LRU at the same entry count.

| Request | Held-out row reads | Distinct rows | Same-request 512 rows | Cross-request 512 rows | Cold LRU, 512 rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock ledger | 31,680 | 5,048 | 59.4% | 2.4% | 52.4% |
| Expedition records | 33,200 | 4,560 | 65.9% | 5.3% | 63.8% |
| Python functions | 30,704 | 4,416 | 71.6% | 1.5% | 74.3% |
| Repeated documentation | 27,584 | 2,792 | 86.2% | 5.5% | 84.7% |

The same-request profile consistently beat the cross-request profile. Cold LRU matched or beat the same-request profile on some inputs at a 512-row budget. At 128 rows, cyclic templates caused cold LRU to miss almost every lookup in three requests. This points to request-aware admission or frequency protection for repeated documents and code. The fixture uses repetitive synthetic inputs and replays reconstructed addresses. Real disk reads, OS page-cache hits, random long-context prompts, and end-to-end latency remain unmeasured.

Raw workstation data is in `results/raw/qwen4-research-20261207-engram.json`.
