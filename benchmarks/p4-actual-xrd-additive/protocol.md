# P4 actual XRD with an additive structure kernel

## Question

Can observed XRD help rank and select strong candidates beyond composition on the frozen P4 histories? The GP uses a separate diffraction-pattern covariance instead of a joint distance on composition and two PCA scores. This diagnostic gives the evaluator actual archived candidate spectra and leaves a prospective, predicted-structure workflow for a separate experiment.

## Matched comparison

Use #28's fixed 10- and 20-observation composition-only histories. Nb–V–Mn–O contributes 48 prefixes from 24 starts on one measured library. Synthetic D contributes 192 prefixes across eight independent generator libraries. Fit the original Matérn 5/2 composition GP. In the additive arm use `(1 - w) K_composition + w K_pattern`, while keeping the baseline composition length scale and the same prior variance convention, output standardization and nugget. Take square roots of unit-total diffraction intensities and compare complete patterns by Euclidean distance, proportional to Hellinger distance. This measures similarity between diffraction patterns and requires no inferred physical phase labels for Nb–V–Mn–O. Normalize pattern distances using the RMS observed pairwise distance.

Select by observed-only marginal likelihood across weights 0.1, 0.25, 0.5, 0.75 and structure lengths 0.25, 0.5, 1, 2, 4 in normalized units. Allow weight zero as the unchanged composition-only model. Keep the same eligible pool, incumbent and expected improvement rule across arms. Save fitted states before evaluating archived candidate spectra. Score choices using the corresponding held-out property labels.

## Synthetic controls

Use the verified archived phase maps, spectra and exact `y = d(x) + λ s(p)` generator. Set `λ = 0`, `sd(d)/sd(s)` and `1` per library to compare composition-only truth, equal marginal standard deviations for the two contributions, and the original structural strength. These cases share phase maps, composition and histories. The optimum and composition-only task difficulty may vary. Evaluate a second additive arm using exact phase fractions instead of spectrum distances to check whether the spectral similarity captures the known phase geometry. The scorer regenerates counterfactual labels from the exact equations over the archived pool. The design uses no adaptive acquisitions and zero new physical measurements.

## Endpoints and interpretation

Primary outcome is one-step EI regret as a percentage of the full property range of each objective. Report the GP mean's recall of the best eligible decile and rank of the best eligible candidate as diagnostics. For both rank and regret define gain as composition minus additive. For recall, use additive minus composition. Report weight-selection and choice-change counts. Use pointwise paired 95% Student t intervals over 24 matched-start means for Nb–V–Mn–O and eight library means for Synthetic D. Also compare synthetic gains at balanced and original strength with the gains at zero strength on the same libraries.

A positive measured regret interval supports proceeding to an observed-only structure forecast test. A rank or recall improvement with unresolved regret leaves a decision-stage question. If the exact phase kernel helps where the spectrum kernel fails on Synthetic D, investigate the representation. If neither helps there, the measured null cannot distinguish lack of signal from model limitations. This test concerns one-step choices with actual candidate XRD available for evaluation, conditional on the specified archived histories and kernels.

[P4 #28](https://github.com/jonmui28/P4/issues/28) · [Additive Gaussian processes](https://papers.nips.cc/paper_files/paper/2011/hash/4c5bde74a8f110656874902f07378009-Abstract.html) · [CAMEO phase-aware optimization](https://www.nature.com/articles/s41467-020-19597-w) · [Expected improvement](https://doi.org/10.1023/A%3A1008306431147)
