# Restored PIMA early XRD attribution

Does measured XRD improve restored PIMA’s early property ranking at matched model capacity?

- [Experiment issue #18](https://github.com/jonmui28/P4/issues/18) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/22b45c2b12294b8ab5cc23ca72c41f66) · [Frozen source](https://github.com/jonmui28/P4/tree/a1e9fab20ed8533b146bf9f1194b8f4a448beefd/benchmarks/pima-xrd-attribution)
- Locust job `177106`
- Started `2026-12-01T06:39:33Z` (UTC)
- Last replay block finished `2026-12-01T06:41:53.220906+00:00` (UTC)
- [Timestamped code archive](0018-20261201T063933Z-p4-pima-xrd-attribution-v1-code.zip)

## Design

[Charter](../benchmarks/pima-xrd-attribution/campaigns/p4-pima-xrd-attribution-v1.json) · [Protocol](../benchmarks/pima-xrd-attribution/protocol.md) · [Worker](../benchmarks/pima-xrd-attribution/historical_worker.py) · [Scorer](../benchmarks/pima-xrd-attribution/score.py)

The Locust replay scored 192 matched prefixes at 10 and 20 observations across 96 histories and eight development libraries. It reused the sealed paired PIMA forecasts and PCA plus ridge scores. The two controls used the historical MAP GP fitter. The masked arm kept the composition encoder and both GP input blocks, with the XRD modules and losses disabled. The replay used zero new measurements.

## Results

Paired PIMA’s top-decile recall gain over the masked encoder was +2.20 percentage points.

| Metric | Mean | 95% interval |
| --- | ---: | ---: |
| Paired PIMA recall (%) | 42.06 | 35.77 to 48.35 |
| Masked PIMA recall (%) | 39.86 | 33.54 to 46.19 |
| Composition-only MAP GP recall (%) | 40.65 | 33.49 to 47.82 |
| PCA plus ridge recall (%) | 44.94 | 37.67 to 52.21 |
| Paired minus masked (pp) | 2.20 | 0.92 to 3.48 |
| Paired minus PCA plus ridge (pp) | -2.88 | -6.54 to 0.78 |

**Prespecified criteria.** xrds lower gt zero passed. xrds positive at least six passed. pca lower at least minus two missed.

## Interpretation and next decision

- Use experiment two for a retrospective XRD pairing test with zero new measurements. On each archived prefix of 10 or 20 observations, compare correctly paired PIMA with the same full PIMA model trained after shuffling the observed spectra among compositions. This directly tests whether the recall gain depends on assigning each measured spectrum to its own composition. The gate for a sequential comparison was missed.
- The attribution comparison used 192 matched prefixes from 96 archived histories across eight synthetic libraries, with zero new acquisitions. Paired and masked PIMA shared eligible candidates, initialization streams, property standardization, GP blocks, MAP priors and restart budgets. PCA plus ridge used the same histories and its original fitting procedure, making it the practical benchmark.
- Paired PIMA improved mean top-decile recall over masked PIMA by 2.20 percentage points (pointwise 95% library-level t interval 0.92 to 3.48). All eight library means were positive, meeting both XRD criteria. The checkpoint means differed: −0.49 points at 10 observations and +4.88 at 20. Against composition alone, the pooled gain was +1.41 points (−1.26 to 4.07).
- Against PCA plus ridge, paired PIMA gained 0.43 recall points at 10 observations and lost 6.18 at 20. The pooled difference was −2.88 points (95% interval −6.54 to +0.78), with positive means in two of eight libraries. The lower bound fell below the required −2-point threshold. The earlier restoration comparison included a 59-observation checkpoint, so its pooled result answers a different question.
- Early secondary metrics also depended on the endpoint. Paired and masked PIMA respectively had range-normalized property RMSE of 0.147 and 0.155, nominal 90% coverage of 88.0% and 89.4%, mean interval widths of 0.406 and 0.482, and uncertainty-to-absolute-error Spearman correlations of 0.450 and 0.343. Their mean greedy next-choice regrets were nearly identical at 40.52 and 40.53. Expected-improvement regrets were 41.52 and 43.58. PCA had the lowest mean property RMSE (0.144) and lower XRD error than paired PIMA (0.329 versus 0.432).

Use experiment two to test whether PIMA’s ranking gain depends on assigning each XRD spectrum to its measured composition. Paired PIMA improved top-decile recall over masked PIMA by 2.20 percentage points across the eight libraries, with a descriptive 95% interval of 0.92 to 3.48 points. The difference was −0.49 points at 10 observations and +4.88 at 20. Masking also disables the spectral losses, so the original comparison leaves two explanations open. Shuffling preserves those losses while breaking the composition–spectrum pairing. The lower bound for paired PIMA versus PCA plus ridge was −6.54 points, below the required −2 points for sequential testing. This retrospective test addresses attribution within fixed histories. Cumulative optimization remains unmeasured.

Use all 192 matched prefixes at 10 and 20 observations from the 96 archived histories. Reuse the sealed paired and masked predictions. For each prefix, refit full PIMA under 10 prespecified random permutations of whole observed spectra, each assigning every spectrum to a different composition. Keep composition–property pairs intact and fit all preprocessing and models on the exact observed rows. Use separate permutation seeds and match the paired arm’s model seeds, architecture, active losses, GP blocks, MAP priors and restart budget. Seal predictions for the same eligible candidates before scoring held-out properties. The primary contrast is paired top-decile recall minus mean shuffled recall within each prefix. Report each checkpoint separately, then average equally over the two checkpoints, 12 starts per library and eight libraries. Report the eight paired library effects and their descriptive 95% t interval. Use shuffled-minus-masked recall to interpret the primary contrast.

The scores describe fixed-history ranking on eight opened Synthetic D libraries. The PCA comparison missed the sequential advancement gate.
