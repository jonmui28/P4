# Frozen Synthetic D holdback comparison

Use the four original holdback libraries referenced by the v2 transfer manifest. The numerical rules, feature dimension, estimator, hyperparameters, preprocessing, acquisition, and model seed labels are identical to the preceding paired development run. The worker differs only in which approved fixture bundle it opens.

Use the prespecified holdback start seed 20781977 to generate twelve paired composition-only maximin starts. Start with ten observed candidates, then make fifty adaptive choices per trajectory. Use the same start in all four libraries and policies. Count 17,280 scheduled virtual evaluation slots and 11,520 computed after deterministic reuse. The experiment has zero physical measurements.

Mean normalized best-so-far simple regret is averaged over evaluations 11–60 inclusive. Each XRD policy must show a positive benefit versus composition-only in every holdback cell and an equally weighted mean benefit of at least 0.02. The joint confirmation criterion requires both policies to pass. Report the NMF versus PCA contrast and the one-point practical margin separately. Bootstrap the twelve shared starts jointly across cells and policies. The inference is conditional on these four held-out libraries.

Freeze the charter and rule before computing any holdback performance. Archived XRD query swaps are separate fixed-history diagnostics. They cannot alter sequential acquisition.
