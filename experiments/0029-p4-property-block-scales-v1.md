# P4 experiment #29 · Separate GP length scales for composition and XRD

Separate scales improved the rank of the best eligible Nb–V–Mn–O candidate when the GP received actual XRD. The change in next-choice regret was inconclusive. Synthetic D showed lower regret with actual XRD under separate scales, while the ridge-predicted XRD arm showed no clear gain.

- Locust Slurm job 178142. The first replay block started on 2026-12-01 at 22:23:19 UTC. The last block completed at 22:24:12 UTC.
- 24 replay blocks, 240 archived prefixes, zero new physical measurements and zero new synthetic acquisitions.
- [Experiment issue #29](https://github.com/jonmui28/P4/issues/29) · [MLflow summary and paired results](http://127.0.0.1:5002/#/experiments/5/runs/6b36ffaa9b824b83a13069c40f645032) · [Timestamped code archive](0029-20261201T222319Z-p4-property-block-scales-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/52f03ea300f4090bf356938ad634a7f420e850ab/benchmarks/p4-property-block-scales)

## Hypothesis and design

Experiment #28 substituted actual archived query spectra into a two-PC property GP with one shared Matérn 5/2 length scale. It found no clear regret improvement from the substitution on the Nb–V–Mn–O library. Here we test whether weighting normalized composition and XRD distances separately helps the same GP use the same two PCs. The Synthetic D archives give a control with an exact relation between phase fractions and property.

Use the same composition-only histories at 10 and 20 observations. Nb–V–Mn–O supplies 48 prefixes from 24 matched starts on one library. Synthetic D supplies 192 prefixes from eight libraries with 12 starts each. Fit both GPs on the history only. The separate-scale model selects the ratio of XRD to composition length scales from nine values between 0.25 and 4 by observed-prefix marginal likelihood. Both kernels use the same expected improvement (EI) rule, incumbent and fixed ridge forecast. The evaluator projects actual query spectra into the sealed PCA basis, calculates choices and then scores those choices against archived properties. Composition-only provides a matched reference.

All 240 ratio-1 fits reproduced the original GP. The shared-scale ridge and actual-XRD choices, ranks, hits, regret and ridge score RMSE also reproduced the #28 records on all 240 prefixes.

[Protocol and decision rule](../benchmarks/p4-property-block-scales/protocol.md) · [Executable charter](../benchmarks/p4-property-block-scales/campaigns/p4-property-block-scales-v1.json) · [Previous replay](0028-p4-structure-error-mechanism-v1.md) · [Rasmussen and Williams, GP covariance functions](https://gaussianprocess.org/gpml/chapters/RW4.pdf) · [Jones et al., expected improvement](https://doi.org/10.1023/A%3A1008306431147)

## Replay results

Regret is in percentage points of the library's full property range. Lower regret and lower rank are better. Both rank columns refer to the best candidate still eligible on each history. Exact hits count prefixes where the global best was eligible.

| Dataset | Property GP and query input | Next-choice regret | Rank by GP mean | Rank by EI | Exact global hits |
| --- | --- | ---: | ---: | ---: | ---: |
| Nb–V–Mn–O | Composition only | 51.46 | 116.65 | 108.85 | 0/46 |
| Nb–V–Mn–O | Shared, ridge XRD | 44.72 | 63.29 | 64.19 | 0/46 |
| Nb–V–Mn–O | Shared, actual XRD | 47.94 | 103.00 | 90.73 | 1/46 |
| Nb–V–Mn–O | Separate, ridge XRD | 44.01 | 85.23 | 108.23 | 1/46 |
| Nb–V–Mn–O | Separate, actual XRD | 47.57 | 89.98 | 69.25 | 1/46 |
| Synthetic D | Composition only | 54.17 | 27.90 | 37.31 | 5/142 |
| Synthetic D | Shared, ridge XRD | 47.05 | 21.93 | 24.70 | 9/142 |
| Synthetic D | Shared, actual XRD | 38.57 | 19.52 | 15.08 | 12/142 |
| Synthetic D | Separate, ridge XRD | 51.14 | 21.94 | 26.05 | 9/142 |
| Synthetic D | Separate, actual XRD | 34.78 | 18.30 | 10.17 | 16/142 |

The differences below compare shared minus separate for each XRD input, with positive values favoring separate scales. The difference in gain is the actual-XRD improvement minus the ridge-XRD improvement. Paired pointwise 95% intervals use 24 matched starts conditional on the physical library, and eight independent library means for Synthetic D. Both checkpoints share the same starts.

| Dataset | Effect | Next-choice regret improvement | GP mean rank improvement | EI rank improvement |
| --- | --- | ---: | ---: | ---: |
| Nb–V–Mn–O | Actual XRD | +0.37 [−3.55, +4.30] | +13.02 [+0.74, +25.30] | +21.48 [+8.97, +33.99] |
| Nb–V–Mn–O | Ridge XRD | +0.71 [−3.87, +5.29] | −21.94 [−43.09, −0.79] | −44.04 [−72.14, −15.95] |
| Nb–V–Mn–O | Difference in gain | −0.33 [−5.61, +4.95] | +34.96 [+6.25, +63.67] | +65.52 [+29.10, +101.95] |
| Synthetic D | Actual XRD | +3.78 [+1.65, +5.91] | +1.21 [−0.46, +2.88] | +4.91 [+1.91, +7.91] |
| Synthetic D | Ridge XRD | −4.10 [−8.75, +0.55] | −0.01 [−1.62, +1.61] | −1.35 [−5.74, +3.04] |
| Synthetic D | Difference in gain | +7.88 [+2.89, +12.86] | +1.22 [−1.36, +3.80] | +6.26 [+2.86, +9.66] |

On Nb–V–Mn–O, the actual-XRD mean-rank improvement was concentrated at 20 observations. It was −11.67 [−23.91, +0.58] at 10 and +37.71 [+18.53, +56.89] at 20. Actual-XRD regret remained inconclusive at both checkpoints. The kernel change altered 27 of 48 actual-XRD decisions and 24 of 48 ridge-XRD decisions. The higher relative mean-rank gain combines a better actual-XRD rank and a worse ridge-XRD rank.

The likelihood selected the minimum scale ratio (0.25, higher weight on XRD distances) in all 192 Synthetic D prefixes and in 26 of 48 Nb–V–Mn–O prefixes. Seven Nb–V–Mn–O prefixes selected the upper bound of 4. The boundary fits leave the best ratio outside this grid unresolved. No choice of grid was made using candidate outcomes.

## Synthetic phase control

At two common eligible candidates per library, hold composition fixed and apply matched positive-direction phase steps along the projected structural gradient and its orthogonal direction. Results are in points of the full property range. Sign agreement excludes exact changes within 10⁻¹² points of zero. These two radii per library form a selected subset, so report its exact contrast separately from #28's broader control.

| Phase direction | Exact mean absolute change | Shared predicted absolute change | Separate predicted absolute change | Shared absolute error | Separate absolute error | Shared sign agreement | Separate sign agreement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sensitive | 2.475 | 0.337 | 0.674 | 2.141 | 1.807 | 84.6% | 91.1% |
| Orthogonal | 0.108 | 0.152 | 0.258 | 0.170 | 0.251 | 58.7% | 60.6% |

The true mean absolute change was about 23 times as large in the sensitive direction. The fitted magnitude ratios were 2.2 for the shared-scale GP and 2.6 for the separate-scale GP. Separate scales recovered some sensitivity and also increased the response to the orthogonal step. The learned response still substantially underestimates the property-sensitive phase effect.

## Interpretation and next step

The result supports a role for input weighting in candidate ranking with actual spectra on the measured library, especially at the later checkpoint. The regret criterion for recovery did not pass. The best eligible candidate usually remained well below the top of the list, even under EI. The study does not isolate whether the regret result comes from insufficient mean ranking near the selection cutoff, posterior uncertainty, or both.

The factory results analyst and next-step proposer recommend replaying the 48 measured prefixes with the existing actual-XRD fits. Keep the inputs, PCA, and GPs frozen. Compare the regret gain from separate scales under posterior-mean-only selection with the gain under EI. Pair both checkpoints within each start and bootstrap the 24 starts for the interval. As a secondary diagnostic, hold each model’s posterior means fixed and apply EI with the other model's candidate-wise posterior standard deviations. Report winner changes, their property differences, and the 10- and 20-observation results separately. This can show whether the improved mean is useful at the selection cutoff and whether the uncertainty term preserves or offsets that change. The named factory outputs are attached to the MLflow summary run under `factory_follow_up`. This is a separate proposed experiment.
