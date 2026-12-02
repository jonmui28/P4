# P4 experiment #30 · Expected improvement and uncertainty on Nb–V–Mn–O

Selecting by posterior mean did not reveal a benefit from using separate composition and XRD length scales. Swapping the GP uncertainty estimates changed almost half of the expected-improvement decisions, with inconclusive pooled effects on regret.

- Locust Slurm job 178168. The replay block ran on 2026-12-01 from 22:35:01 to 22:35:04 UTC.
- 48 archived prefixes from 24 matched starts. Zero new physical measurements, simulated acquisitions, or GP refits.
- [Experiment issue #30](https://github.com/jonmui28/P4/issues/30) · [MLflow run and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/b1bf9e393c9344f3a2c1dc4c1654d95d) · [Timestamped code archive](0030-20261201T223501Z-p4-nbvmno-ei-swap-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/e0c6ad51692fa6517e79ef1b5bd25aaead8f5712/benchmarks/p4-nbvmno-ei-swap)

## Hypothesis and design

P4 #29's separate length scales improved the rank of the best eligible Nb–V–Mn–O candidate with actual archived XRD. Its expected improvement (EI) choice did not clearly improve. We tested whether selecting by mean alone would reveal a gain and whether the posterior standard deviations redirected EI away from higher-property candidates.

Reuse the sealed two-PC GP fits at 10 and 20 observations, and keep eligible pools, the incumbent and tie handling fixed. Project actual candidate XRD into the saved PCA basis for evaluation. For each GP, choose the candidate with the highest mean, the highest native EI, and the highest EI after replacing its candidate-wise standard deviations with the other GP's. Save these decisions before scoring against archived properties. Both native EI arms reproduced choice, regret, rank and optimum-hit checks from #29 on all 48 prefixes.

[Protocol](../benchmarks/p4-nbvmno-ei-swap/protocol.md) · [Executable charter](../benchmarks/p4-nbvmno-ei-swap/campaigns/p4-nbvmno-ei-swap-v1.json) · [P4 #29 report](0029-p4-property-block-scales-v1.md) · [Jones et al. on expected improvement](https://doi.org/10.1023/A%3A1008306431147)

## Main comparison

Next-choice regret is the gap from the best eligible candidate in percentage points of the full library property range. Lower is better. The exact global optimum was still eligible on 46 of the 48 prefixes.

| Selection rule | Shared-scale regret | Separate-scale regret | Shared / separate exact hits |
| --- | ---: | ---: | ---: |
| Highest GP mean | 45.95 | 47.79 | 1 / 0 |
| Native EI | 47.94 | 47.57 | 1 / 1 |
| EI with other GP's standard deviations | 49.35 | 50.81 | 1 / 0 |

Positive gains favor separate scales. The prespecified primary contrast is mean-selection gain minus native EI gain. Paired pointwise 95% intervals use a 20,000-draw bootstrap of the 24 starts, with both checkpoints averaged within start for pooled results. These intervals are conditional on one physical library.

| Checkpoint | Mean-selection gain | Native EI gain | Mean gain minus EI gain |
| --- | ---: | ---: | ---: |
| Pooled | −1.84 [−5.55, +1.35] | +0.37 [−3.35, +3.94] | **−2.21 [−7.14, +1.36]** |
| 10 observations | −3.59 [−10.94, +2.63] | +1.10 [−5.42, +6.85] | −4.69 [−11.03, +0.01] |
| 20 observations | −0.09 [−1.96, +1.63] | −0.35 [−3.95, +3.85] | +0.26 [−4.31, +4.43] |

At 20 observations, #29's separate-scale actual-XRD GP moved the best eligible candidate up 37.71 positions on average by mean. In this replay, switching scale models changed the mean-selected candidate in 15 of 24 cases at that checkpoint, with nine better and six worse outcomes. The mean-selection regret gain was near zero. The best eligible candidate can move substantially up the list while the selected property changes little on average.

## Fixed-mean uncertainty swaps

Positive swap improvement means lower regret after replacing standard deviations. The signed improvements use all 48 prefixes, including unchanged choices. Hybrid scores isolate a component of EI at a frozen mean and leave GP calibration unevaluated.

| Mean held fixed | Changed EI choices | Changed choices better / worse | Pooled swap improvement |
| --- | ---: | ---: | ---: |
| Shared GP | 23/48 | 10 / 13 | −1.41 [−5.20, +2.09] |
| Separate GP | 22/48 | 9 / 13 | −3.24 [−7.82, +0.42] |

The separate-scale GP's mean paired with shared-scale uncertainty performed worse at 10 observations (−5.86 [−12.50, −0.64] points). That is a secondary checkpoint comparison. At 20 observations the same swap had a −0.63-point estimate and an interval crossing zero.

## Interpretation and next step

The replay shows that the uncertainty term can substantially change which point EI selects. There was no clear separate-scale advantage for it to mask in mean-only selection. The point estimate of the primary contrast favors EI for capturing the scale change, with an interval spanning zero. The result does not establish how much independent property information exists in the original XRD spectrum, and it does not establish how these methods perform in a deployable trajectory with predicted XRD.

The factory results analyst and next-step proposer recommend comparing two versus three observed-only PCs where the history supports a third component. Fit both representations on the same observations, keep the GP and EI rules matched within each kernel arm, and report how many histories support the third component at each checkpoint. Use actual XRD only for evaluation. A useful improvement there would motivate a separate test with predicted query scores. The full factory analysis and proposal are in the MLflow run under `factory_follow_up`.
