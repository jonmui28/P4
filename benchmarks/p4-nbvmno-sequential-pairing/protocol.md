# P4 sequential XRD pairing on Nb–V–Mn–O

## Question

Does the archived Nb–V–Mn–O advantage of two-PC PCA plus fixed RBF ridge recur on fresh matched starts, and does the advantage depend on correctly pairing observed compositions and spectra? Experiment #27 compared real-data trajectories to composition-only but included a tuned XRD predictor as its third arm. Experiment #11 tested intact versus shuffled spectra over complete trajectories on Synthetic D.

## Frozen comparison

Use the same checksum-pinned 300-candidate measured Nb–V–Mn–O archive as #27. Build 48 distinct ten-point maximin starting sets from composition only. Use the original #27 construction with a new prespecified seed, rejecting any duplicate set or any set used in #27 irrespective of ordering. Use the same ordered start in all three arms. The first adaptive choice for each of the two original policies must reproduce on all 24 earlier starts before running the fresh comparison.

1. Composition-only optimization with the original Matérn 5/2 property GP and expected improvement (EI).
2. The original two-PC PCA plus fixed RBF ridge policy with observed XRD paired to each measured composition and band gap. Predict XRD scores from composition for candidate scoring.
3. The same policy with the whole observed spectra reassigned to observed compositions before fitting the predictor and property GP. Reuse #11's derangement routine with a frozen new shuffle seed keyed by start and prefix length. Composition and measured band gap stay paired. Use only spectra acquired by this arm, and verify every reassignment after replay.

Fit each policy on its own history, using only observed outcomes and spectra for fitting. The acquisition scores unselected compositions and receives neither their spectra nor properties. Each policy makes 50 further selections without replacement. The replay charges 10 initialization slots and 50 adaptive slots per policy and start, totaling 144 trajectories and 8,640 archived slots. This uses zero new physical or simulated observations.

## Endpoint and decision

The primary outcome is the restricted mean number of evaluations to the exact archived optimum, with a miss charged 60 and an initialization hit charged 10. Report exact hits by 60 separately. Secondary outcomes are mean best-so-far regret over evaluations 11–60 and terminal regret. Regret is in percentage points of the full archive property range. Compare all three arms using paired pointwise 95% percentile bootstrap intervals from 20,000 draws of the 48 matched starts. Use positive gains for a faster or more accurate test policy. The intervals are conditional on the measured pool and start scheme.

Evidence of a repeatable advantage attributable to pairing requires positive lower interval bounds for intact versus composition-only and intact versus shuffled on time to target. The shuffled-versus-composition comparison shows whether the permutation itself harms optimization. An advantage over shuffle alone is insufficient evidence of a useful gain. This is an end-to-end pairing control that changes both the composition-to-spectrum predictor and the property GP's fitted inputs. It does not test a second material library or identify which model stage accounts for an effect. Stop after scoring the fixed budget.

[Measured trajectory replay #27](https://github.com/jonmui28/P4/issues/27) · [Synthetic D pairing replay #11](https://github.com/jonmui28/P4/issues/11) · [Jones et al., expected improvement](https://doi.org/10.1023/A%3A1008306431147)
