# P4 experiment #34 · Actual XRD with an additive structure kernel

Actual archived XRD improved the next expected-improvement choice slightly on Nb–V–Mn–O. The effect was concentrated at 10 observations. On Synthetic D, the spectral kernel helped when the exact objective included a structural contribution, and the gain was largest at the original structural strength.

- Locust job 178299. The first replay block started on 2026-12-01 at 23:38:22 UTC. The last block completed at 23:38:36 UTC.
- 48 measured histories and 192 Synthetic D histories. Three synthetic objective strengths gave 624 total history–objective cases. Zero new physical measurements or adaptive acquisitions. Synthetic counterfactual labels were evaluated on the existing pools.
- [Experiment #34](https://github.com/jonmui28/P4/issues/34) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/e85dfabdb55f4aa98ac7a8d5ed776a3d) · [Timestamped code archive](0034-20261201T233822Z-p4-actual-xrd-additive-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/2b6485dd35c7a806049b86f5a543e47dd7eace8f/benchmarks/p4-actual-xrd-additive)

## Hypothesis and design

Can diffraction-pattern similarity help the property GP choose a better candidate when actual candidate XRD is available? Compare the original composition-only Matérn 5/2 GP with an additive GP that mixes its composition covariance with a separate covariance on XRD patterns. Use Hellinger geometry on the unit-total spectra so the pattern term can use the entire measured pattern. Reuse the baseline composition length scale, observation rows, incumbent and expected improvement (EI) rule. Choose structure weights and lengths using observed-only marginal likelihood and allow a weight of zero. The evaluator receives actual query spectra after fitting, then uses archived property labels to score the choices.

For Synthetic D, verify the exact archived phase maps, patterns and generator. Compare the original objective `direct + structural` with two counterfactuals where the structural contribution is absent or scaled to share the direct term's marginal standard deviation. Keep the phase map, candidate compositions and histories fixed. An additional synthetic arm uses exact phase fractions instead of spectra for the structural covariance. The composition-only task gets harder as the objective changes, so each comparison is against its baseline for that same objective.

[Protocol](../benchmarks/p4-actual-xrd-additive/protocol.md) · [Executable charter](../benchmarks/p4-actual-xrd-additive/campaigns/p4-actual-xrd-additive-v1.json) · [Prior mechanism replay #28](0028-p4-structure-error-mechanism-v1.md) · [Additive Gaussian processes](https://papers.nips.cc/paper_files/paper/2011/hash/4c5bde74a8f110656874902f07378009-Abstract.html) · [Expected improvement](https://doi.org/10.1023/A%3A1008306431147)

## Results

The primary outcome is regret of the next EI choice in points of each objective's full property range. Positive gains indicate lower regret or higher top-decile recall than composition-only. Top-decile recall is the percentage of the truly best eligible decile in the GP mean's predicted top decile. The paired pointwise 95% t intervals are across 24 matched-start means on one measured library or eight Synthetic D library means.

| Cohort | Structure input | Composition regret | Structure regret | Regret reduction | Top-decile recall gain |
| --- | --- | ---: | ---: | ---: | ---: |
| Nb–V–Mn–O | Actual XRD | 51.46 | 48.42 | +3.04 [+0.16, +5.92] | +0.79 [−0.33, +1.91] |
| Synthetic D, zero structural effect | Actual XRD | 1.49 | 1.49 | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| Synthetic D, zero structural effect | Exact phase fractions | 1.49 | 1.49 | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| Synthetic D, equal contribution SDs | Actual XRD | 31.83 | 23.30 | +8.54 [+3.23, +13.85] | +7.29 [0.92, +13.65] |
| Synthetic D, equal contribution SDs | Exact phase fractions | 31.83 | 22.66 | +9.18 [+2.80, +15.55] | +11.35 [3.60, +19.09] |
| Synthetic D, original strength | Actual XRD | 54.17 | 36.85 | +17.32 [+11.15, +23.49] | +19.76 [15.53, +23.99] |
| Synthetic D, original strength | Exact phase fractions | 54.17 | 32.99 | +21.18 [+14.09, +28.28] | +25.50 [18.66, +32.34] |

On Nb–V–Mn–O, the regret gain was +5.99 [+0.18, +11.79] at 10 observations and +0.09 [−0.38, +0.57] at 20. The XRD term received nonzero weight on 22 of 48 prefixes and changed 10 choices. The best eligible candidate's GP mean rank improved by 3.29 positions on average with a paired interval of −2.63 to +9.21. The ranking and recall improvements remained inconclusive. At synthetic strength zero, both structure arms selected weight zero on every prefix. At original strength, the spectra term received nonzero weight on 189 of 192 prefixes and the exact-phase term on 185 of 192.

A post hoc sensitivity check showed seven better and three worse measured selections. Leave-one-start estimates ranged from +2.28 to +3.23 points. The 95% interval included zero after removing four of the 24 starts, one at a time. This puts the small positive lower bound in context.

## Interpretation

This whole-pattern structure term improved retrospective next-choice regret slightly on measured Nb–V–Mn–O. The interval just clears zero, and the pooled benefit comes almost entirely from the earlier checkpoint. Synthetic D provides a control where the structural term is known. The spectral advantage grew as that term grew and vanished when it was removed. The exact-phase reference showed the same pattern. These simulated controls support the proposed mechanism for the generator family. On the measured library, the tests evaluate candidate spectra supplied by the evaluator, with incremental gains from predicting those spectra and cumulative optimization benefits still open.

The factory results analyst and next-step proposer recommend a separate masked forecast replay. Freeze each fitted property GP and compare EI with actual candidate XRD versus forecasts using only each prefix's observations, alongside composition-only EI. Prespecify a practically important loss in regret before scoring. The comparison would show how much of the actual-XRD gain this forecaster can retain without using unknown candidate spectra. The composition-based forecasts and a sequential campaign remain future tests. The advisory record and sensitivity data are in MLflow under `factory_follow_up`.
