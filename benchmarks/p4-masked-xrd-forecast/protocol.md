# P4 masked XRD forecast replay

## Question

Does forecast XRD retain the one-step regret reduction from actual candidate spectra in #34? Use the same 48 Nb–V–Mn–O histories from 24 starts, with checkpoints at 10 and 20 observations. Compare composition-only EI, actual-XRD additive EI, and forecast-XRD additive EI. Restore the exact archived GP fits, kernel weights, length scales, eligible pools and incumbents. The only difference between the latter two arms is the candidate spectrum supplied to the frozen property GP.

## Observed-only forecast

Convert observed unit-total intensities to their square roots, matching the additive kernel's Hellinger geometry. Forecast a query from a nonnegative normalized weighted average in that coordinate space, then renormalize to unit Euclidean norm. Squaring its coordinates produces a nonnegative unit-total predicted spectrum. Use Gaussian weights based on composition distances. Select a bandwidth by leave-one-out mean squared Hellinger loss on the observed spectra, comparing normalized composition lengths 0.125, 0.25, 0.5, 1, 2, and 4 and an equal-weight mean. Use the smoother option for exact ties.

The forecast worker uses only observed spectra and known compositions. Seal the forecast mixtures, predicted property means and uncertainties, EI values and next choices before evaluation. The scorer checks the forecast records, recomputes actual-XRD and composition choices, and uses query property labels only after all choices are calculated. The two reference arms must reproduce #34's choice, regret and ranking metrics on all 48 histories.

## Analysis and decision

Primary contrasts are composition-only minus forecast regret and forecast minus actual-XRD regret, in percentage points of the full property range. Positive values of the second contrast represent loss from forecasting. Use pointwise paired 95% Student t intervals over 24 matched-start means, with both checkpoints averaged within start for the pooled estimate. Report checkpoints separately. Treat a pooled gain over composition with a positive lower bound and a pooled loss relative to actual XRD with an upper bound below 2 points as evidence of retention. The 2-point margin is an operational threshold for this replay, chosen before execution.

Report forecast versus actual choice changes and their realized regret differences, top-decile recall, GP mean rank of the best eligible candidate, held-out Hellinger errors, and errors in candidate-to-observed spectral covariance at the two choices. Keep the results conditional on this single library and these frozen histories. There are zero new measurements or property-GP refits.

[P4 #34](https://github.com/jonmui28/P4/issues/34) · [Additive Gaussian processes](https://papers.nips.cc/paper_files/paper/2011/hash/4c5bde74a8f110656874902f07378009-Abstract.html) · [Expected improvement](https://doi.org/10.1023/A%3A1008306431147)
