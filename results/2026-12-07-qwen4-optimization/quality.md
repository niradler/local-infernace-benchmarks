# Quality guard for inference variants

These fixtures look for a regression on the same short reasoning tasks and one long input. The script independently computes the expected answers, runs Qwen4 with temperature zero, a fixed seed, and thinking disabled, and saves each actual answer. A change in wording is not scored as a regression when the JSON values match.

| Task | Expected behavior | Score |
| --- | --- | ---: |
| Dependency schedule | Compute all earliest starts and project finish from a six-task dependency graph | 2 fields |
| Constrained allocation | Maximize value with a budget, a prerequisite, an exclusion, and a tie-break rule. The answer key enumerates all subsets | 3 fields |
| Long-context stock reconciliation | Reconcile stock, shipments, receipts, and packaging using the three relevant records distributed across 600 archive entries | 4 fields |

The scored check can reveal errors in these outputs or changes in the model's ability to follow the JSON format. Identical scores do not establish unchanged quality across languages, held-out coding tasks, tools, or the entire 256K context. Inspect actual field differences and compare against the control before attributing a failure to an optimization. The local raw JSON includes the exact output, expected fields, score, token counts, and request time.

| Profile | Schedule | Allocation | Stock | Total |
| --- | ---: | ---: | ---: | ---: |
| [Studio eight experts](matrix-routing-top-8-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [Studio four experts](matrix-routing-top-4-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [Studio 50% CPU cache misses](matrix-20261207-fit-2816-cache-cpu-miss-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [Q4 KV at 4,352 MiB fit](matrix-headroom-20261207-control-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [Q4 KV and 256 MiB expert cache](matrix-headroom-20261207-cache-256-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [Q8 KV at 4,352 MiB fit](matrix-headroom-20261207-kv-q8-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [F16 KV at 4,352 MiB fit](matrix-headroom-20261207-kv-f16-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |
| [MTP depth two at 4,352 MiB fit](matrix-headroom-20261207-mtp-2-16k-quality.md) | 0/2 | 0/3 | 1/4 | 1/9 |
| [MTP depth four at 4,352 MiB fit](matrix-headroom-20261207-mtp-4-16k-quality.md) | 2/2 | 0/3 | 1/4 | 3/9 |

At a 4,352 MiB requested fit, the expert cache and Q8 KV each returned a feasible allocation worth 30. The Q4 control and F16 returned a feasible allocation worth 27. All missed the optimum of 32. The fixed fixture detects output changes, and the equal field scores do not establish exact numerical parity.

MTP depth two failed a task the same-fit control solved. The task D depends on both A, which ends at minute four, and B, which ends at minute three. The control started D at minute four and finished the project at minute 11. The depth-two run started D at minute three and finished the project at minute 10. This establishes a quality difference on the tested deployment profiles. Enabling the drafter can also change automatic runtime placement and kernels, so the probe does not isolate the operation that changed the output. A teacher-forced logit and token-parity run is needed to diagnose it.

The eight-expert run returned a feasible allocation worth 30 versus the optimum of 32. The four-expert run returned an infeasible JSON allocation while identifying the optimum later in prose. The stock error grew from 65 to 106 units with four experts. The coarse field score masks both differences. In the separate CPU-miss probe the allocation was feasible and worth 27. The stock answer repeated the eight-expert control's 174, so these responses do not establish a CPU-miss quality penalty. [Matched routing experiment](approximate-routing.md)
