# P4 Nb–V–Mn–O PCA dimension replay

Does a third observed-only XRD principal component improve the choice made by expected improvement (EI)? Experiment #29 found a ranking benefit from separate property-GP length scales with two PCs. Experiment #30 tested the acquisition step and found no clear next-choice benefit from selecting by mean or exchanging uncertainty estimates.

## Matched comparison

Replay the 48 archived composition-only prefixes from #29. They consist of 24 starts on one measured library and two checkpoints per start, at 10 and 20 observations. On each prefix, fit one centered SVD to the observed spectra after unit-total intensity normalization. Compare the first two and first three directions. A third component is eligible when its singular value exceeds `1e-10 * max(1, largest singular value)`, matching the scale of the earlier two-PC rank safeguard. This threshold tests numerical support. The third component's explained variance is reported separately.

Reapply the original observed RMS pairwise-distance normalization to each PCA dimension. This controls the overall scale of the XRD block and allows the relative weighting of its first two coordinates to change when a third is included. Refit both the shared-scale and separate-composition/XRD-scale Matérn 5/2 GP using the same procedure, nugget, bounds and ratio grid as #29. The ratio-1 kernel is the shared reference. Hold the eligible pool, incumbent, tie rule and native EI fixed. The evaluator uses actual archived query XRD after the fits are saved, calculates candidate choices, and then opens the query property labels to score them. The two-PC choices, regret, ranks, optimum hits and length-scale ratios must reproduce #29. The archived composition-only regret is a descriptive reference.

## Outcomes and stopping

The primary effects are three-PC minus two-PC next-choice regret within each kernel. Regret is in percentage points of the full property range. Negative differences favor three PCs. Report the best eligible candidate's rank by GP mean and by EI, changes in choices and exact optimum hits. Use a 20,000-draw paired percentile bootstrap of the 24 starts with seed 140736, combining both prefixes within each start for pooled estimates. Report both checkpoints separately. Both kernel-arm intervals are pointwise.

Report results conditional on numerical support and for the full-cohort rule that falls back to two PCs where the third is unsupported. The latter uses evaluator-only actual XRD. Evidence of useful improvement would motivate a separate predicted-XRD replay. Stop after the fixed cohort is scored. It adds zero physical measurements and zero synthetic acquisitions.

[P4 #29](https://github.com/jonmui28/P4/issues/29) · [P4 #30](https://github.com/jonmui28/P4/issues/30) · [Rasmussen and Williams, GP covariance functions](https://gaussianprocess.org/gpml/chapters/RW4.pdf) · [Jones et al. on expected improvement](https://doi.org/10.1023/A%3A1008306431147)
