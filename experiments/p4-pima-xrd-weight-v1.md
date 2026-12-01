# Restored PIMA XRD loss-weight replay

Does doubling the weight of direct composition-to-XRD reconstruction improve held-out spectra and early property ranking?

- [Experiment issue #21](https://github.com/jonmui28/P4/issues/21) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/888a439a7f9842ad8c9e7db0776ef59f) · [Frozen source](https://github.com/jonmui28/P4/tree/d684fb2060703f1f6253e08152c2978709db6272/benchmarks/pima-xrd-weight)
- Locust job `177138`
- Started `2026-12-01T07:34:18Z` (UTC)
- Last replay block finished `2026-12-01T07:38:08.880221+00:00` (UTC)
- [Timestamped code archive](0021-20261201T073418Z-p4-pima-xrd-weight-v1-code.zip)

## Design

[Charter](../benchmarks/pima-xrd-weight/campaigns/p4-pima-xrd-weight-v1.json) · [Protocol](../benchmarks/pima-xrd-weight/protocol.md) · [Worker](../benchmarks/pima-xrd-weight/historical_worker.py) · [Scorer](../benchmarks/pima-xrd-weight/score.py)

Replay the same 10- and 20-observation prefixes of 96 archived composition-only histories across eight Synthetic D development libraries. The 192 matched treatment fits changed only the direct composition-to-XRD reconstruction weight from 1.5 to 3.0. The replay reused checksum-verified restored PIMA, PCA plus ridge and masked PIMA control scores. Seeds, training rules, numerical environment, preprocessing and the MAP GP procedure were matched. XRD NRMSE is the root error on held-out, L1-normalized spectra divided by the root error of predicting the observed mean spectrum. Top-decile recall measures the fraction of truly top-decile held-out candidates recovered by predicted mean ranking. There were zero new simulated acquisitions and zero physical measurements.

## Results

The mean XRD NRMSE reduction versus restored PIMA was +0.049 normalized error units.

| Metric | Mean | 95% interval |
| --- | ---: | ---: |
| Weighted PIMA XRD NRMSE | 0.384 | 0.345 to 0.422 |
| Restored PIMA XRD NRMSE | 0.432 | 0.384 to 0.481 |
| PCA plus ridge XRD NRMSE | 0.329 | 0.279 to 0.378 |
| XRD NRMSE reduction vs restored PIMA | 0.049 | 0.028 to 0.069 |
| Weighted PIMA top-decile recall (%) | 41.99 | 36.30 to 47.67 |
| Restored PIMA top-decile recall (%) | 42.06 | 35.77 to 48.35 |
| PCA plus ridge top-decile recall (%) | 44.94 | 37.67 to 52.21 |
| Recall gain vs restored PIMA (pp) | -0.07 | -2.25 to 2.10 |
| Recall gain vs masked PIMA (pp) | 2.12 | 0.56 to 3.69 |
| Recall gain vs PCA plus ridge (pp) | -2.95 | -6.24 to 0.34 |

**Prespecified criteria.** XRD NRMSE improvement over restored PIMA passed. Top-decile recall improvement over restored PIMA missed. Positive recall gain over masked PIMA passed. Positive masked comparison in at least six libraries passed. PCA recall lower-bound margin of -2 percentage points missed.

### Results by observation count

| Observations | XRD NRMSE reduction vs restored | Recall gain vs restored (pp) | Recall gain vs PCA plus ridge (pp) |
| ---: | ---: | ---: | ---: |
| 10 | +0.043 | -0.80 | -0.37 |
| 20 | +0.055 | +0.65 | -5.53 |

## Interpretation and next decision

The spectral criterion passed in all eight development libraries. Recall improved over the masked control in 8 of eight libraries. The paired recall interval against restored PIMA spans zero, and the PCA comparison falls below the prespecified lower-bound margin.

The factory’s results analyst and next-experiment proposer recommended closing the replay without advancing this variant to a sequential test. The full role records and per-prefix scores are attached in MLflow.

The intervals are paired where the metric is a gain and descriptive across eight reused development libraries. Fixed histories test held-out forecasts. Sequential acquisition performance and generalization to fresh libraries remain open.
