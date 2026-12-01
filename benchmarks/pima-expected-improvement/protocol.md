# PIMA GP Expected Improvement replay

Does using GP predictive uncertainty change or improve the next-candidate choice of the P4 shared-latent model?

Use the 96 archived composition-only histories and five checkpoints from [P4 issue 12](https://github.com/jonmui28/P4/issues/12). Fit the original paired PIMA, masked PIMA, and PCA-plus-ridge surrogates on exactly the same data and with their original seeds and preprocessing. Once per model and checkpoint, compute the GP posterior at eligible, unmeasured compositions. For the two latent models, use only the composition encoder to score candidates. No unmeasured property or spectrum enters model fitting or selection.

Save two candidate recommendations from each model's same posterior. Greedy chooses by largest predictive mean. Expected Improvement (EI) uses the mean and standard deviation on the original property scale and the best property observed in the prefix as incumbent. Use noiseless predictive variance, zero exploration offset, and smallest candidate ID for exact ties. At zero variance, use the positive part of mean minus incumbent. Require exact parity with every archived greedy recommendation before scoring any EI contrast.

The primary score is the reduction in normalized next-choice regret from paired PIMA greedy to paired PIMA EI. Compare masked PIMA under both rules as a check on whether any improvement is specific to using XRD, and report paired PIMA EI against masked PIMA EI and PCA-plus-ridge EI. Report how often EI changes the choice. Score recommendations from sealed archive truth after selection, average matched gains within each library, then give each of the eight development libraries equal weight. Descriptive pointwise 95% Student t intervals use the eight library means. This history replay estimates one-step effects. Testing cumulative optimization requires a separate sequential design.

There are 2,880 offline recommendations, including 1,440 greedy parity controls. The replay uses zero new simulated acquisitions and zero physical measurements.
