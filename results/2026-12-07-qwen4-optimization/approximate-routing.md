# Approximate routing and quality

This test changes the maximum selected experts per token while holding the checkpoint, KV format, batch settings, and fit target fixed. Each route variant must be confirmed in the native engine log. The three reasoning tasks are an exploratory quality check.

- [Top 8 quality](matrix-routing-top-8-16k-quality.md). The native log confirmed 8 selected experts.
- Top 6 completed both fresh retrievals with six experts confirmed. One replay was unusually slow. The run crossed the VRAM floor at 1,186 MiB, so its quality probe was skipped.
- [Top 4 quality](matrix-routing-top-4-16k-quality.md). The native log confirmed 4 selected experts.

| Experts per token | Prefill tok/s | Decode tok/s | 16K fresh median | Minimum free VRAM | Scored fields |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 3,246 | 98.4 | 7.76 s | 1,721 MiB | 3/9 |
| 6 | 3,409 | 97.2 | 7.48 s | 1,186 MiB | Skipped |
| 4 | 3,601 | 95.0 | 7.31 s | 1,778 MiB | 3/9 |

Top four improved the tested prefill rate by about 11%, lowered the decode rate by 3%, and cut the fresh request by about 6%. These are two-run screening results. The exact-field scores tied, but inspection exposed two regressions. The eight-expert output selected A and D, a feasible allocation with cost 11 and value 30. The four-expert output's only JSON selected A, D, E and F, which costs 18 against a budget of 12 and omits F's required B. It later cited the optimal B, C and F in prose but never corrected the JSON under the fixed output budget. In the stock question, absolute closing-stock error rose from 65 (174 versus 109) to 106 (215 versus 109). The small latency change and these failures do not support enabling reduced routing in the daily profile.
