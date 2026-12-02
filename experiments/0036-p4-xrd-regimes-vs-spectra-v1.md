# P4 experiment #36 · Inferred XRD regimes versus whole-spectrum forecasts

The inferred-regime forecast did not improve optimization on this Nb–V–Mn–O library. The whole-spectrum forecast located the unique optimum more often in the observed trajectories, but its time-to-target advantage remained uncertain. Composition-only search had the lowest mean regret over the full budget.

- Locust Slurm job 178757. The first replay block started on 2026-12-02 at 04:54:22 UTC. The last block completed at 04:55:18 UTC.
- 48 matched fixed histories and 144 sequential trajectories through 60 evaluations. The sequential replay used 8,640 archived slots and zero new measurements.
- [Experiment #36](https://github.com/jonmui28/P4/issues/36) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/c56213c7816b42ffb4fdf41bfbc14289) · [Timestamped code archive](0036-20261202T045422Z-p4-xrd-regimes-vs-spectra-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/de49afd9b703769c8a9c749eb961a78c450e003e/benchmarks/p4-xrd-regimes-vs-spectra)

## Hypothesis and design

Experiment #35 found that a whole-pattern forecast preserved little of the actual-XRD next-choice gain in the point estimate. This comparison asks whether predicting a coarser grouping of diffraction patterns helps the optimizer more. The Nb–V–Mn–O archive has no validated phase labels. The model uses three inferred diffraction regimes as proxies for phase regions.

The regime policy clusters only the observed square-root intensity profiles using Ward linkage, predicts the most likely group from composition and adds a same-regime covariance to the existing composition GP. The spectral policy predicts the complete square-root intensity profile and uses the #34 whole-pattern covariance. Both tune from observed data and choose by expected improvement. The criterion for training the structure forecast depends on what it predicts. For the regimes, it is leave-one-out Brier loss. For the spectra, it is leave-one-out squared Hellinger loss. The regime model and covariance are inspired by phase-aware search. CAMEO uses a phase-mapping stage and region-specific property GPs.

On the 48 fixed #35 histories, score the three deployable policies and two evaluator-only controls. The actual-spectrum control supplies archived candidate XRD. The actual-regime control assigns the archived candidate pattern to the nearest centroid learned from observed spectra. These controls measure individual choices made with additional candidate information. On the 48 matched starting sets from #32, each of the three deployable policies receives the same 10 initial observations and makes 50 adaptive choices using its own history. Those replays measure performance through the entire budget.

[Protocol](../benchmarks/p4-xrd-regimes-vs-spectra/protocol.md) · [Executable charter](../benchmarks/p4-xrd-regimes-vs-spectra/campaigns/p4-xrd-regimes-vs-spectra-v1.json) · [P4 whole-spectrum replay #35](0035-p4-masked-xrd-forecast-v1.md) · [CAMEO](https://doi.org/10.1038/s41467-020-19597-w)

## Fixed-history diagnostic

Composition, actual spectra, and forecast spectra reproduced #35's choices and regret across all 48 histories. Refitting the spectrum forecast as used in the sequential policy also reproduced the sealed acquisition scores. Regret is in percentage points of the full property range. Each fixed-history regret measures the gap to the best available archived candidate. Pointwise paired 95% intervals use the 24 starts.

| Policy | Regret at 10 observations | Regret at 20 observations | Pooled regret | Pooled gain versus composition [95% interval] |
| --- | ---: | ---: | ---: | ---: |
| Composition only | 49.96 | 52.97 | 51.46 | |
| Actual whole spectrum | 43.97 | 52.88 | 48.42 | +3.04 [0.16, 5.92] |
| Forecast whole spectrum | 48.60 | 53.09 | 50.85 | +0.62 [−1.89, 3.12] |
| Regime assigned using actual XRD | 49.84 | 58.02 | 53.93 | −2.47 [−4.52, −0.42] |
| Predicted regime | 49.84 | 52.87 | 51.36 | +0.11 [−2.39, 2.61] |

Predicted regimes matched the labels assigned using actual candidate spectra on 87.48% of eligible candidates on average (85.62% to 89.33%). This measures agreement with the observed-trained grouping. The regime kernel received nonzero weight on 14 of 48 histories, including three early histories. Supplying spectrum-assigned regimes changed nine decisions relative to predicted regimes, all at 20 observations. The regime forecast performed similarly to the whole-spectrum forecast overall. Its regret gain was −0.51 points (−4.11 to +3.09). Supplying actual spectra through the coarse grouping failed to recover the measured whole-pattern benefit on these histories.

## Equal-budget sequential replay

All 48 composition-only trajectories reproduced the #32 endpoint scores. Time to the exact archived optimum charges 60 evaluations for a miss and counts hits by 60 separately. Mean adaptive regret averages best-so-far regret over evaluations 11–60. The intervals below use 20,000 paired bootstrap draws over the 48 starts, conditional on the measured library.

| Policy | Exact hits by 60 | Capped mean evaluations to optimum | Mean adaptive regret | Final regret |
| --- | ---: | ---: | ---: | ---: |
| Composition only | 17/48 | 52.85 | 18.15 | 8.89 |
| Forecast whole spectrum | 22/48 | 50.79 | 23.07 | 15.33 |
| Predicted regime | 15/48 | 54.65 | 20.14 | 11.28 |

| Contrast | Evaluations saved [95% interval] | Mean adaptive regret reduction [95% interval] |
| --- | ---: | ---: |
| Predicted regime over whole spectrum | −3.85 [−7.83, +0.02] | +2.93 [−0.39, +6.33] |
| Predicted regime over composition | −1.79 [−3.92, +0.27] | −1.98 [−3.74, −0.38] |
| Whole spectrum over composition | +2.06 [−2.08, +6.38] | −4.92 [−8.26, −1.58] |

Both structure policies had higher trajectory regret than composition-only. Only the whole-spectrum arm had more exact hits, and its paired intervals for the change in hit rate and time to target included zero. This archive has one exact optimum, so an increase in exact hits can coexist with slower progress across the budget.

## Interpretation

Predicting the coarse regime was fairly accurate by its own label-agreement measure. It conferred little one-step value, and passing actual spectra through the same regime representation left higher regret than composition-only. This points to a limitation of the tested grouping or same-regime covariance. Improving classification accuracy alone is unlikely to recover the actual whole-spectrum benefit in this replay. The result concerns three XRD-derived groups and one additive property GP on one archive. A CAMEO-style test with validated phase regions and region-specific models remains a distinct comparison.

The factory results analyst and next-step proposer recommend keeping composition-only as the default for low mean trajectory regret on this library and closing this inferred-regime branch. They would reopen the phase-aware comparison when independently validated phase labels are available, using matched starts, a common budget and a record of which structural information is available at each selection. The decision and evidence are stored under `factory_follow_up` in MLflow.
