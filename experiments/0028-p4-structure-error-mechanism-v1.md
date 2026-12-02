# P4 structure errors and acquisition rankings

Does replacing predicted XRD scores with actual candidate scores change optimization decisions, and how does the direction of known phase error affect those decisions?

- [Experiment issue #28](https://github.com/jonmui28/P4/issues/28) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/724903f30bba4ab4b9c33ad74553eb83) · [Frozen source](https://github.com/jonmui28/P4/tree/931ef828305e8e3ac0cfe5579a9880aecfb9bef8/benchmarks/structure-error-mechanism)
- Locust job 177440
- Started 2026-12-01T14:10:03Z (UTC)
- Last block finished 2026-12-01T14:10:43.307721+00:00 (UTC)
- [Timestamped code archive](0028-20261201T141003Z-p4-structure-error-mechanism-v1-code.zip)

## Design

Replay the 10- and 20-observation composition-only prefixes from issues 26 and 27. This gives 192 Synthetic D prefixes across eight libraries and 48 prefixes from one measured Nb-V-Mn-O library. Fit each prefix's PCA basis, scale, and property GP using its observed rows. Seal both deployable predictors and decisions before the evaluator projects actual candidate spectra into that basis. The evaluator substitutes actual XRD scores in the same already fitted property GP. It uses true properties after selecting the candidate. The replay adds zero synthetic acquisitions and zero physical measurements.
[Protocol](../benchmarks/structure-error-mechanism/protocol.md) · [Charter](../benchmarks/structure-error-mechanism/campaigns/p4-structure-error-mechanism-v1.json) · [Synthetic D archive](0026-p4-synthetic-d-sequential-tuned-structure-v2.md) · [Measured archive](0027-p4-experimental-structure-replay-v1.md) · [Jones et al. on expected improvement](https://doi.org/10.1023/A%3A1008306431147)

## Predicted and actual XRD choices

Regret and paired gains are in percentage points of the full property range. Lower regret, rank, and score RMSE are better. Ranks refer to the best candidate still eligible on each history. The hit count refers to a true global optimum that was still available. Descriptive pointwise 95% paired intervals use eight Synthetic D library means and 24 Nb-V-Mn-O matched starts conditional on one physical library.

| Dataset | Query feature source | One-step regret | Rank by property mean | Rank by EI | Global hits / eligible prefixes | PCA score RMSE |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic D | Fixed RBF ridge | 47.05 | 21.9 | 24.7 | 9/142 | 0.196 |
| Synthetic D | Tuned Matérn | 42.41 | 21.7 | 19.4 | 12/142 | 0.142 |
| Synthetic D | Actual candidate XRD | 38.57 | 19.5 | 15.1 | 12/142 |  |
| Nb-V-Mn-O band gap | Fixed RBF ridge | 44.72 | 63.3 | 64.2 | 0/46 | 0.180 |
| Nb-V-Mn-O band gap | Tuned Matérn | 46.36 | 98.4 | 104.3 | 0/46 | 0.162 |
| Nb-V-Mn-O band gap | Actual candidate XRD | 47.94 | 103.0 | 90.7 | 1/46 |  |

| Dataset | Ridge gain over Matérn | Actual XRD gain over ridge | Actual XRD gain over Matérn |
| --- | ---: | ---: | ---: |
| Synthetic D · Pooled | -4.64 [-6.40, -2.88] | +8.48 [+3.20, +13.76] | +3.84 [-0.75, +8.44] |
| Synthetic D · 10 observations | -2.18 [-6.40, +2.04] | +7.49 [-0.39, +15.37] | +5.31 [-1.85, +12.46] |
| Synthetic D · 20 observations | -7.10 [-11.67, -2.52] | +9.47 [+3.51, +15.44] | +2.38 [-2.54, +7.30] |
| Nb-V-Mn-O band gap · Pooled | +1.64 [-3.69, +6.98] | -3.23 [-8.35, +1.90] | -1.58 [-5.49, +2.32] |
| Nb-V-Mn-O band gap · 10 observations | +0.99 [-6.58, +8.56] | -2.52 [-9.89, +4.85] | -1.53 [-8.25, +5.20] |
| Nb-V-Mn-O band gap · 20 observations | +2.30 [-3.19, +7.79] | -3.93 [-9.17, +1.31] | -1.64 [-5.10, +1.82] |

## Exact ranking reversal check

Let a be the actual-XRD acquisition choice and b the predicted-XRD choice. Let m be their actual-XRD EI gap and e be predicted-input EI minus actual-XRD EI. The predicted advantage of b is exactly e(b) − e(a) − m. A positive gap gives a strict reversal. This identity identifies how much acquisition error was needed to change the recommendation. The true property separately determines whether the changed choice was favorable.

| Dataset | Predictor | Choices changed | Strict reversals | Differences at numerical ties |
| --- | --- | ---: | ---: | ---: |
| Synthetic D | Fixed RBF ridge | 128 | 128 | 0 |
| Synthetic D | Tuned Matérn | 114 | 114 | 0 |
| Nb-V-Mn-O band gap | Fixed RBF ridge | 31 | 31 | 0 |
| Nb-V-Mn-O band gap | Tuned Matérn | 23 | 23 | 0 |

## Synthetic D phase error direction

The generator gives y = d(x) + s(p), where p is the simplex of phase fractions. For each candidate, compute the gradient of s and subtract its mean across the three phases to project it onto the sum-zero plane. Compare positive and negative perturbations along the projected unit gradient and its orthogonal direction. Both use the same feasible radius at each candidate. The exact generator evaluates the structural-value change. The surrogate receives the perturbed candidate spectrum while the true candidate properties and observed data stay fixed. For a step of size r along a unit direction v, Taylor expansion gives a leading change of r times the dot product of the projected gradient with v. Along the gradient this is r times the gradient norm. Along the orthogonal direction it vanishes to first order. The analytical gradient matched centered finite differences throughout the archive.
[Synthetic D generator](https://github.com/jonmui28/P4/blob/19a5e0bc50f379ac834549089949631bac5a4ce6/benchmarks/synthetic-d-transfer/transfer_models.py) · [Perturbation implementation](../benchmarks/structure-error-mechanism/phase_diagnostics.py)

The mean radius was 0.0057 on the phase-fraction scale. It reached the 0.02 cap for 17.1% of candidate records, and 0.00% had zero radius.

| Error direction | Mean absolute true structural change | Mean absolute EI change | Extra one-step regret vs actual XRD | Choice change |
| --- | ---: | ---: | ---: | ---: |
| Sensitive | 0.815 | 0.00169 | -0.874 | 5.2% |
| Orthogonal | 0.026 | 0.00141 | -0.829 | 6.8% |

Sensitive-minus-orthogonal paired effects in range-scaled points with 95% intervals. absolute true change +0.788 [+0.595, +0.982] · absolute ei change +0.00028 [-0.00012, +0.00068] · excess regret -0.045 [-1.048, +0.959].

## Interpretation

On Synthetic D, tuned Matérn improved one-step regret relative to ridge by 4.64 points. Substituting actual XRD improved it by 8.48 points relative to ridge. The incremental effect over tuned Matérn remains uncertain. On the measured Nb-V-Mn-O library, tuned Matérn had lower score RMSE than ridge. The oracle substitution gave no clear regret gain over either predictor and placed the best eligible candidate lower by predicted property mean, at 103rd versus 63rd for ridge. This leaves a downstream explanation involving the representation, property GP, or acquisition rule open.

The Synthetic D finite perturbations changed the true structural term about 31 times as much along the sensitive direction as along the orthogonal one. The two directions gave similar fitted EI perturbations and inconclusive differences in one-step regret. These small feasible perturbations test local sensitivity on the archived histories.

The exact phase calculation applies to Synthetic D. The comparable XRD-input substitution on Nb-V-Mn-O can identify a prediction bottleneck within the fitted policy, with its physical phase law unresolved. The common-history design scores the next choice. The full paired records and factory analysis are in MLflow.
