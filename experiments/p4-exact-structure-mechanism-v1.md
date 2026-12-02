# P4 experiment #37 · Exact XRD scores versus exact phase fractions

Supplying exact candidate XRD scores improved early search on Synthetic D. The effect on best-so-far regret at the 20-measurement endpoint was inconclusive. Exact phase fractions and exact PCA scores performed similarly, and the two PCA scores recovered the true fractions to numerical precision.

- Locust Slurm job 178859. Replay started at 01:26:47 EST and finished at 01:27:09 EST on December 2, 2026 (06:26:47 and 06:27:09 UTC).
- Eight previously studied Synthetic D libraries and 12 matched starts per library. There were 384 evaluated trajectories, of which 192 were reused from #26 and 192 were new exact-input simulations. The two new arms used 3,840 observation slots, including 1,920 adaptive selections. Zero physical measurements.
- [Experiment #37](https://github.com/jonmui28/P4/issues/37) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/122cb65c849346bab8a760237d71ab8a) · [Timestamped code archive](0037-20261202T062647Z-p4-exact-structure-mechanism-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/e60e019/benchmarks/p4-exact-structure)

## Hypothesis and design

If forecasts of candidate PCA scores lose optimization-relevant information, replacing those forecasts with exact scores should improve selections under the same property GP. If the PCA feature geometry is important, feeding exact phase fractions could also change performance.

Reuse #26's composition-only and tuned Matérn mean forecast trajectories through measurement 20. Each policy receives the same 10 initial observations within a library and start, then selects 10 additional candidates and updates on its own observations. The exact-PCA arm fits PCA on observed spectra and encodes eligible candidates using their true simulated spectra. The exact-phase arm encodes true fractions in two Euclidean simplex coordinates with the same observed-only scaling. The structural arms share the property GP specification and expected-improvement rule. Candidate property values are revealed after selection. The exact arms receive privileged candidate structure for evaluation.

In a separate fixed-history analysis, reproduce the forecast policy on all 960 archived adaptive histories. Keep its fitted property GP fixed when substituting exact PCA scores. Fit the same property GP specification with exact phase coordinates to test the effect of changing the input geometry. For each history, learn an affine map from the observed exact scores to their phase fractions, then check reconstruction on eligible candidates.

[Protocol](../benchmarks/p4-exact-structure/protocol.md) · [Sequential forecast benchmark #26](https://github.com/jonmui28/P4/issues/26) · [Earlier fixed-history score swap #28](https://github.com/jonmui28/P4/issues/28) · [Earlier exact-fraction test #34](https://github.com/jonmui28/P4/issues/34)

## Sequential results

Regret is the gap from the best measured property to the library optimum, expressed in percentage points of that library's full property range. The primary outcome is regret at measurement 20. Mean adaptive regret averages the best-so-far regret after measurements 11–20. An optimum hit is an exact match to the best property in the candidate pool.

| Policy | Regret at measurement 20 (pp) | Mean adaptive regret (pp) | Optimum hits by measurement 20 |
|---|---:|---:|---:|
| Composition only | 17.34 | 33.93 | 50/96 |
| Forecast XRD PCA scores | 2.92 | 20.66 | 81/96 |
| Exact XRD PCA scores | 2.34 | 17.01 | 90/96 |
| Exact phase fractions | 2.35 | 17.55 | 89/96 |

| Paired gain (positive means lower regret) | Regret at measurement 20 [95% interval] | Mean adaptive regret [95% interval] |
|---|---:|---:|
| Forecast PCA over composition | +14.43 [11.72, 17.13] | +13.27 [8.82, 17.73] |
| Exact PCA over forecast PCA | +0.58 [−1.64, 2.80] | +3.64 [1.80, 5.49] |
| Exact fractions over exact PCA | −0.01 [−1.19, 1.17] | −0.54 [−1.36, 0.28] |

Intervals are descriptive paired t intervals over eight library means, with starts matched within library. Exact PCA and forecast PCA had the same terminal regret on 80 of 96 paired starts. Exact PCA had lower regret on 12 and the forecast had lower regret on four. Hit counts are descriptive, and the count within one point of the optimum matched the exact-hit count for all four policies. These libraries and both archived baselines were evaluated previously in #26.

## Mechanism

On 960 fixed histories, the exact-PCA substitution changed 550 choices and reduced next-choice regret by 8.38 pp [5.66, 11.10] under the same property GP. Exact fractions performed similarly to exact PCA, with a head-to-head gain of −0.36 pp [−1.47, 0.75]. These fixed-history scores use the best eligible candidate as the reference and score the selected point itself. The sequential results use the best property found so far.

The two exact scores recovered the three phase fractions on unseen candidates with a maximum absolute error of \(1.67\times10^{-15}\) in fraction units. Synthetic D constructs every spectrum from a linear mixture of three fixed fingerprints. The fractions sum to one, leaving two independent coordinates. Exact PCA preserves this information here, although it weights distances differently from Euclidean phase coordinates.

The matched comparisons identify forecast error as a source of lost value early in this search. The terminal gain remains uncertain, and the exact-fraction comparison gives little reason to replace PCA on this generator. Improvements to the downstream property GP were outside the tested interventions. The experiment provides no direct measurement of recoverability or forecast error on a physical XRD library.
