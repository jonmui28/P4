# P4 Nb–V–Mn–O expected improvement component replay

## Question

P4 #29 showed that a separate GP length scale for each input block improved the rank of the best eligible candidate with actual XRD. The next-choice regret from expected improvement (EI) changed little. Does the GP mean improve the selected property on these histories, and does posterior uncertainty offset that change?

## Frozen comparison

Replay all 48 Nb–V–Mn–O prefixes at 10 and 20 observations from 24 archived starts. Leave the GP fits, eligible candidates, actual-XRD projection, observed incumbent, and candidate-index tie rule fixed. Reuse the saved model states and two-PC basis from #29. The decision command reads spectra only and writes the posterior mean, standard deviation, EI and all candidate choices. The scoring command then joins archived property labels and verifies the two native actual-XRD EI choices, regret, ranks and optimum-hit status against #29. There are zero new physical or simulated acquisitions and zero GP refits.

Evaluate mean-only selection and the original Gaussian EI separately for the shared-scale and separate-scale models. For the two diagnostic swaps, apply the same EI formula with one GP's means and the other GP's candidate-wise posterior standard deviations. These hybrid scores isolate changes in the uncertainty term at a fixed mean. They are diagnostic counterfactuals and are not alternative fitted GPs. Actual XRD stays evaluator-only.

[P4 #29](https://github.com/jonmui28/P4/issues/29) · [Jones et al., expected improvement](https://doi.org/10.1023/A%3A1008306431147)

## Outcomes and stopping

Use next-choice simple regret in percentage points of the full library property range. For each rule compute the gain from changing shared scales to separate scales as shared regret minus separate regret. The primary paired contrast is the mean-selection gain minus the EI gain. A positive contrast indicates that mean selection captured more of the gain from separate scales. Evidence that uncertainty offset useful means requires a positive mean-selection gain and a consistent result from the fixed-mean standard-deviation swaps. A negative contrast favors EI for capturing the gain. Report a wide interval as unresolved.

Average the two checkpoints within each start and use a percentile bootstrap across 24 starts with 20,000 draws and seed 140736. Use the same draws for all paired endpoints and report checkpoint-specific estimates separately. Secondary outcomes include each swap's regret change, winner changes, and the signed archived property differences when the winner changes. All intervals are conditional on this specific library. Stop after comparing these 48 prefixes.
