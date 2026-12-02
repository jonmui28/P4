# P4 inferred XRD regimes and whole-spectrum forecasting

## Question

Can a coarse structure prediction preserve more optimization value than a forecast of the entire diffraction pattern? The Nb–V–Mn–O archive provides spectra and measured band gaps. Use inferred diffraction regimes as proxies for phase regions because the prepared archive contains no validated phase assignments.

## Policies

Use the original composition-only Matérn 5/2 GP as the baseline. The whole-spectrum arm uses the #34 additive covariance and the #35 observed-only Gaussian-weighted square-root intensity forecast. The sequential version refits these same procedures as observations accrue. For the regime arm, cluster only observed square-root intensity profiles into three groups by Ward linkage. Three is a prespecified representation choice. No property measurements enter the clustering. Estimate regime probabilities for unmeasured compositions by Gaussian weighting of the observed labels. Select the bandwidth over the #35 grid by observed-only leave-one-out Brier loss and choose the most likely label. Keep the same observed composition GP and use an additive covariance based on whether two specimens share a regime. Select the additive weight from the same grid as the whole-spectrum arm, including zero. Use the same expected-improvement rule and candidate-index tie rule for each policy.

## Fixed-history and sequential comparison

First compare both forecast policies at the same 48 #35 histories, at 10 and 20 observations. Verify the frozen composition-only, spectral forecast and actual-spectrum choices and regret against #35. Also verify that refitting the prospectively used spectral procedure reproduces the archived forecast acquisition scores. For the evaluator-only regime arm, assign the archived candidate spectrum to the nearest observed regime centroid. This gives a reference for how the regime GP would perform with measured XRD under the inferred grouping. It supplies no physical phase labels. Report agreement between predicted and spectrum-assigned regimes and the difference between actual and predicted structural decisions.

Then replay all three deployable policies on the matching 48 ten-specimen starting sets from #32, with 50 subsequent selections and a 60-evaluation cap. Each policy learns only from its own history, and each XRD policy receives the spectrum when a candidate is selected. Charge the same initial and adaptive slots and verify composition-only results against #32. The replay uses 144 trajectories, 8,640 archived slots, and zero new measurements. A regime label assessed with the archived candidate spectrum is available only for the fixed-history evaluation.

## Endpoints

Sequential primary outcome is restricted mean evaluations to the unique archived exact optimum, charging 60 for misses. Report hit fraction, mean adaptive regret and final regret. Use paired 95% percentile bootstrap intervals over 48 starts and 20,000 draws. Fixed-history primary outcome is next-choice regret relative to the best eligible property in percentage points of the full archive range. Use paired pointwise t intervals over 24 starts. Report the two checkpoints separately. A positive head-to-head gain means the inferred-regime policy found the target sooner or had lower regret. Compare both forecast policies to composition-only. The design tests these specific methods on one closed pool. Changing the structure representation also changes the structure covariance, so interpret sequential results as comparisons of the complete policies.

[CAMEO](https://doi.org/10.1038/s41467-020-19597-w) · [P4 masked whole-spectrum replay #35](https://github.com/jonmui28/P4/issues/35) · [P4 measured trajectory replay #32](https://github.com/jonmui28/P4/issues/32)
