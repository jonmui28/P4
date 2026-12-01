# P4 Nb–V–Mn–O shuffle robustness and random-feature control

## Questions

Does the advantage of shuffled XRD over intact XRD in #32 recur with fresh randomization seeds? Can random features with the same observed scale as the PCA scores reproduce it?

## Frozen comparison

Use the 300-candidate Nb–V–Mn–O archive and exact 48 ten-specimen starts from #32. Reuse its archived composition-only, intact two-PC PCA plus fixed RBF ridge, and original shuffled-XRD outcomes. Before running the new arms, reproduce all 50 adaptive choices and spectrum assignments on the first start with the original shuffle seed `387129713`.

Run two policies per start and seed, each with 50 adaptive choices using its own history. Prespecify four fresh seeds `387129731`, `387129763`, `387129797`, and `387129827`.

1. **Shuffled XRD.** Use the #32 whole-spectrum derangement at every model update with the new seed. Include only spectra already observed by this policy. Preserve composition–property pairs.
2. **Random features.** Draw two Gaussian columns for the previously observed specimens, keyed to seed, start and number of observations, using a separate random stream. Center and orthogonalize the columns, then set their variances to match the two observed PCA score variances at that update. The variance pair is the sole XRD input to this control. The random values assigned to specimens carry no composition–spectrum pairing. They are generated before scoring candidates and redrawn at each update to match the timing of the shuffle intervention.

Both new arms use #32's downstream fixed RBF ridge feature prediction, observed-only normalizations, Matérn 5/2 property GP, expected improvement and candidate-index tie rule. Evaluate candidate compositions using predicted features. Unselected property values and spectra remain evaluator-only until chosen. The scorer verifies every new derangement and regenerates every random feature draw from the recorded scale pair and randomization state. Run 384 scored trajectories and charge 23,040 archived evaluation slots, of which 3,840 are initialization. The separate parity run uses archive observations. There are zero new physical or simulated measurements.

## Analysis and decision

The primary outcome is evaluations to the exact archived optimum restricted to 60, with initialization hits charged 10 and misses charged 60. Report hits by 60 and mean best-so-far regret over evaluations 11–60, with terminal regret as a secondary summary. For each seed, report both comparisons to intact XRD and composition-only, plus random features versus shuffled XRD. Positive gains favor the first named policy. For pooled comparisons, average over the four seeds within each start, then resample the 48 matched starts with 20,000 paired bootstrap draws and seed `140736`. Report each seed’s mean effect and the range across the four seeds separately. Intervals are conditional on the chosen seeds and one measured library.

Consistent positive shuffle gains over intact across seeds with a positive pooled interval support recurrence on this archive. If the random-feature policy also beats intact, an advantage can arise without the physical pairing. Use the direct random-versus-shuffle contrast to check whether the random control recovers the size of the shuffle advantage. A nonsignificant direct difference does not establish equivalence. If shuffling wins and random features do not, matching the PCA variances alone is insufficient to account for the shuffled policy’s advantage. This is a replay of one closed pool and a comparison of these interventions.

[Measured pairing experiment #32](https://github.com/jonmui28/P4/issues/32) · [Synthetic D pairing experiment #11](https://github.com/jonmui28/P4/issues/11)
