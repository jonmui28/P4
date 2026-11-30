# P4 Synthetic D Stage 1

This benchmark compares composition-only Bayesian optimization with two history-fitted XRD features from PCA or NMF. The primary score is PCA regret minus NMF regret across adaptive evaluations 11â€“60, normalized by the archive's fixed property range. Positive values favor NMF.

Each of the 12 factory steps is one matched start block. The scheduled budget is 4,320 simulated evaluations, including initialization in all six armâ€“seed combinations. Composition-only and PCA are deterministic and share one trajectory per start across the two seed labels. The resulting budget for computed trajectories is 2,880 evaluations. The fixed-history XRD swaps use zero scheduled evaluations. This charter covers Stage 1 and zero physical measurements.

## Prepare the archived inputs

Pass the local PIMA oracle-ablation ZIP to the benchmark's `prepare.py`. It verifies the expected archive member digests and extracts two Synthetic D data files to the ignored `runs/input/` directory. It also derives the 12 ordered start lists from the composition array alone. Verify the staged charter with the factory CLI using the approved worker profile. The approval phrase binds the charter, source files, data, frozen starts, and remote profile.

## Model and reporting

- Composition and encoded feature blocks use separate history-based RMS pairwise scales. PCA uses centered SVD. NMF uses 20 random coordinate-descent restarts, up to 400 iterations per fit, with a tolerance of 1e-4. It selects the smallest finite reconstruction error from valid rank-three fits and records convergence and restart geometry.
- Both XRD arms predict two normalized feature coordinates using RBF kernel ridge regression with length scale 1 on the normalized composition block and ridge penalty 0.001. Property GPs use a MatÃ©rn 5/2 kernel with a fixed nugget of 1e-6 and deterministic length-scale optimization over [0.03, 10]. EI uses the observed incumbent. Exact ties use the lowest archive row index.
- After 10, 19, 39, and 59 observations of the composition-only histories, the evaluator scores predicted and query-known XRD features through the same fitted model. It logs both scores and computes alternate-restart diagnostics when near-best NMF fits disagree in geometry.
- The worker returns campaign traces, fixed-history diagnostics, and start-level paired effects to the shared P4 MLflow experiment. The results include paired bootstrap intervals, early and final regret, attainment, and retrospective phase coverage. The factory's reporting flow saves a per-experiment Markdown report and publishes the P4 experiment issue linked to the MLflow run.

The preparation command stages only the pinned synthetic library. The reviewed PIMA pairing tests and realistic spectral variations each require a separate design and approval.
