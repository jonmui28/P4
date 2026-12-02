# P4 experiment #31 · Two versus three XRD principal components on Nb–V–Mn–O

All 48 archived histories supported a third principal component. Adding it worsened the average rank of the best eligible candidate for both GP kernels. The regret estimates favored retaining two components, with uncertainty about the magnitude and direction of the regret change.

- Locust Slurm job 178182. The replay block ran on 2026-12-01 from 22:43:44 to 22:43:47 UTC.
- 48 matched histories from 24 starts on one measured library. Zero new physical measurements or simulated acquisitions.
- [Issue #31](https://github.com/jonmui28/P4/issues/31) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/7a1b910f57954a83b8edc3aa3e297459) · [Timestamped code archive](0031-20261201T224344Z-p4-nbvmno-pca-dimension-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/5eb2d36018eb671b73454f570360aa779a236627/benchmarks/p4-nbvmno-pca-dimension)

## Hypothesis and design

Experiments #29 and #30 found no clear next-choice improvement from separate GP scales or switching from expected improvement (EI) to mean-only selection. This replay tests whether the two-PC representation omitted a useful third spectral direction. It uses the same composition-only histories at 10 and 20 observations.

Fit one PCA basis per history using only observed spectra. Retain three components when the third singular value exceeds `1e-10 * max(1, largest singular value)`. Use the same first two directions in both arms. Normalize each full XRD block by its observed RMS pairwise distance, as in #29. This keeps the normalization procedure fixed while letting the first two coordinates' weights within that block change when PC3 is added. Refit the shared- and separate-scale Matérn 5/2 GPs for each dimension using the same optimizer and hyperparameter bounds as #29. Hold candidate eligibility, incumbent, EI and tie handling fixed. Use archived candidate spectra only to evaluate the frozen fits, then use held-out properties to score choices.

Both two-PC arms reproduced the #29 choices, rankings, regret, exact hits and scale ratios across all 48 histories. Every 10-observation prefix had observed PCA rank 9 and every 20-observation prefix had rank 19. The median fraction of observed spectral variance explained by PC3 was 15.5% at 10 observations and 13.6% at 20 observations. With full numerical support, the rank-gated and rank-supported results coincide.

[Protocol](../benchmarks/p4-nbvmno-pca-dimension/protocol.md) · [Executable charter](../benchmarks/p4-nbvmno-pca-dimension/campaigns/p4-nbvmno-pca-dimension-v1.json) · [Block-scale replay #29](0029-p4-property-block-scales-v1.md) · [EI replay #30](0030-p4-nbvmno-ei-swap-v1.md)

## Results

Regret is in percentage points of the full library property range. Both rank columns refer to the best eligible candidate. Lower is better. The exact global optimum remained eligible in 46 histories and each XRD arm selected it once.

| Property GP | XRD representation | Next-choice regret | Rank by GP mean | Rank by EI |
| --- | --- | ---: | ---: | ---: |
| Shared scale | 2 PCs | 47.94 | 103.00 | 90.73 |
| Shared scale | 3 PCs | 49.08 | 111.29 | 98.63 |
| Separate scales | 2 PCs | 47.57 | 89.98 | 69.25 |
| Separate scales | 3 PCs | 49.68 | 100.02 | 81.73 |

The archived composition-only reference regret was 51.46 points on the same histories. The paired differences below are three PCs minus two. Positive values indicate higher regret or worse rank. Intervals are pointwise paired 95% bootstrap intervals from 20,000 resamples of starts, with both checkpoints averaged within each start for the pooled effects.

| Property GP | Checkpoint | Change in regret | Change in mean rank | Change in EI rank |
| --- | --- | ---: | ---: | ---: |
| Shared scale | Pooled | +1.13 [−1.69, +4.37] | +8.29 [+1.83, +14.63] | +7.90 [+1.46, +14.33] |
| Shared scale | 10 | +1.51 [−1.28, +6.34] | −1.42 [−8.96, +7.29] | −1.42 [−11.04, +9.58] |
| Shared scale | 20 | +0.76 [−3.41, +4.59] | +18.00 [+6.33, +29.58] | +17.21 [+7.08, +27.08] |
| Separate scales | Pooled | +2.11 [−1.50, +5.66] | +10.04 [+1.90, +18.25] | +12.48 [+6.10, +18.92] |
| Separate scales | 10 | −0.53 [−5.91, +3.80] | −14.71 [−26.13, −4.62] | −4.71 [−12.75, +2.62] |
| Separate scales | 20 | +4.76 [−0.41, +10.77] | +34.79 [+19.21, +51.46] | +29.67 [+17.00, +42.83] |

Adding PC3 changed 19 of 48 shared-scale choices (9 better and 10 worse) and 26 separate-scale choices (10 better and 16 worse). At 10 observations the separate-scale GP's mean ranked the best candidate higher with three PCs. Mean rank deteriorated at 20 observations, and regret improvements were inconclusive at both checkpoints.

## Interpretation

The third component explained a noticeable share of observed spectral variance, with no clear average next-choice benefit under either fitted GP. Retain two PCs as the reference for this pipeline. The design tests adding PC3 together with the standard block normalization and GP refit. It leaves the value of PC3 at a different weight and that of other spectral representations unresolved. The results concern the next choice with actual query XRD on one library. The earlier deployable two-PC and ridge result in #27 came from complete sequential trajectories with predicted XRD and answers a different question. [Measured sequential replay #27](0027-p4-experimental-structure-replay-v1.md)

The factory results analyst and next-step proposer recommend stopping the PC3 branch on this library. The early improvement in rank with separate scales leaves open an effect on a full sequential campaign, but the inconclusive early regret result and poorer later ranking are insufficient grounds to advance PC3. The factory analysis and decision are in MLflow under `factory_follow_up`.
