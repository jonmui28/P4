# P4 separate composition and XRD length scales

## Question

Does the single shared length scale contribute to the weak actual-XRD decisions in the Nb–V–Mn–O archive? The hypothesis is that learning one distance scale per input block improves both the posterior mean rank of the best eligible candidate and the regret of the next expected-improvement (EI) choice. Synthetic D supplies a control with a known composition and phase property relationship.

## Frozen replay

Use P4 #28's 240 composition-only prefixes at 10 and 20 observations. The measured archive contributes 48 prefixes from 24 starts in one Nb–V–Mn–O library. Eight Synthetic D libraries contribute 192 prefixes from 12 starts each. The source and decision references are pinned to the approved P4 #28 archive. Both cohorts contribute zero new physical or simulated acquisitions. The charter schedules 24 offline replay blocks, one per archived start.

Replay the same observed-only two-PC projection and joint block normalization. Use a shared Matérn 5/2 property GP as the nested reference. For common scale ℓ and ratio r = ℓ_XRD / ℓ_composition, set ℓ_composition = ℓ / √r and ℓ_XRD = ℓ√r. Select among nine ratios 2^(k/2), k = −4 through 4, by observed-prefix marginal likelihood, retaining the original optimizer, nugget and common-scale bounds. Break exact ties toward the ratio nearest 1 on the log scale, then the smaller ratio. Verify the separately computed ratio-1 GP reproduces the reference fit.

Seal the fitted GP states, projection, ridge feature predictions and deployable candidate choices before the scoring step. The scorer first projects actual archived candidate spectra in the sealed basis and makes EI choices in the archived eligible pool. It then uses query property labels for scoring. Fixed ridge and actual XRD are crossed with shared and separate-scale GPs. Composition-only is an additional matched reference. EI uses the same implementation, incumbent, and ascending candidate-index tie rule as #28. Abort on mismatched archived decisions, rankings, regret, eligibility, or ridge score RMSE.

[P4 #28 experiment](https://github.com/jonmui28/P4/issues/28) · [Rasmussen and Williams, covariance functions](https://gaussianprocess.org/gpml/chapters/RW4.pdf) · [Jones et al., expected improvement](https://doi.org/10.1023/A%3A1008306431147)

## Outcomes and decision

The primary outcome is one-step realized EI regret as a percentage of the full library property range. The diagnostic companion is the GP posterior mean rank of the best eligible candidate. Report its EI rank, exact hits, choice changes, selected ratios, and the mean and uncertainty of the selected and best eligible candidates. All comparisons hold the history fixed.

For both main endpoints, calculate ridge score minus actual-XRD score within each kernel. Subtract this gain in the shared kernel from the gain in the separate-scale kernel. Report all cells and the absolute change in the actual-XRD cell to distinguish an improvement there from a deterioration in the ridge arm. Use pointwise paired 95% t intervals by averaging both checkpoints within starts and, for Synthetic D, averaging starts within each library. Keep checkpoint-specific results and both cohorts visible. Nb–V–Mn–O inference is conditional on one measured library.

Run a Synthetic D sensitivity control using the frozen perturbation code and the smallest and largest positive radii among candidates eligible on every prefix in each library. At each radius and fixed composition, score the baseline and the positive-direction endpoints along the projected phase gradient and its orthogonal direction. Record predicted and exact signed changes in property, their errors, and agreement in sign. Report the exact contrast in this subset alongside the fitted contrast. The approximately 31-fold prior contrast used the broader archive.

Stop after the fixed replay. An improvement attributable to weighting requires positive intervals for both paired differences in gain and absolute improvement in the actual-XRD cell for both main endpoints. An improved posterior mean rank with inconclusive EI regret suggests inspecting acquisition choices and posterior uncertainty. If rank remains inconclusive, test two versus three PCs with the same property GP where the measured observed-prefix spectra support a third PC. A deployable full sequential replay would be a separate experiment. The offline workload cap is 6,144 fit or score evaluations, counting three posterior means per radius, per kernel and per prefix in the phase control.
