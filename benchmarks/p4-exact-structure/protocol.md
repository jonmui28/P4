# Exact structural inputs in sequential Synthetic D optimization

## Question

How much of the difference between predicted structure and known structure comes from forecasting candidate XRD scores? Does the property model use exact XRD scores and exact phase fractions differently on the same synthetic system?

## Design

Reuse the eight Synthetic D libraries and all 12 matched starts per library from P4 #26. Each trajectory has ten initial observations and ten adaptive selections. Archive the composition-only and PCA plus tuned Matérn 3/2 mean trajectories through observation 20. Run two additional exact-information policies with the same composition coordinates, RMS feature scaling, Matérn 5/2 property Gaussian process, expected improvement, eligible-pool rule and candidate-ID tie rule. Each policy trains on its own observations at every selection.

- Exact XRD PCA scores use PCA fitted to the observed spectra, then project eligible candidates' true synthetic spectra through that same basis. The fixed-history substitution holds the property GP and all observed inputs shared with the forecast arm.
- Exact phase fractions use two orthonormal coordinates of the three true fractions. Each candidate's coordinates preserve Euclidean distances in fraction space. Normalize the structure block using the same observed-only scaling as for PCA and refit the same property GP.

The exact-feature arms are diagnostics with access to candidate structure. Candidate property values enter only after selection. The synthetic fixture, generator and baseline histories are pinned to #26. Rebuild phase fractions and verify spectra and properties against the archived arrays. At adaptive checkpoints 10–19 on every forecast-arm history, reconstruct its original choice exactly, substitute each exact input on that history, and score choice changes and regret. Fit a linear map with intercept from observed PCA scores to observed fractions and check round-trip error for eligible candidates. Record normalized PCA and fraction distance differences. Synthetic spectra mix three fixed fingerprints, so a full-rank two-score map can preserve all phase information while changing the GP's distance geometry.

## Outcomes

Use normalized best-so-far simple regret at observation 20 as the primary outcome. Compute paired contrasts across starts within each library, then weight the eight libraries equally. Report pointwise descriptive 95% paired t intervals over the library means. Report the regret curve, average regret over observations 11–20, and the number of exact and within-one-point hits (one percent of the property range). For fixed-history diagnostics, score the next candidate against the best eligible candidate and report selection changes. This diagnostic does not gate sequential scoring.

Report 384 evaluated trajectories, including 192 reused from #26 and 192 new simulations. There are 7,680 total observation slots, including 3,840 slots in the new arm trajectories, of which 1,920 are adaptive selections. The experiment uses zero physical measurements.

[P4 #26](https://github.com/jonmui28/P4/issues/26) · [P4 #28](https://github.com/jonmui28/P4/issues/28) · [P4 #34](https://github.com/jonmui28/P4/issues/34)
