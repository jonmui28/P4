# P4 sequential tuned structure GP validation

## Question

Does a likelihood-tuned Matérn 3/2 predictor of XRD structure improve full adaptive optimization? Does integrating the same structure GP's variance improve the choices beyond evaluating expected improvement at its mean?

## Frozen comparison

Run four policies on eight independently seeded fresh Synthetic D libraries, with 12 matched ordered ten-composition maximin starts per library and 50 adaptive choices per policy and start.

- Composition-only Bayesian optimization, identical to issue 11.
- Two-component PCA plus the original fixed RBF ridge structure predictor, identical to issue 11.
- PCA with the likelihood-tuned Matérn 3/2 structure GP from issue 25, evaluated at the predicted mean score pair.
- The same PCA and likelihood-tuned Matérn 3/2 structure GP, averaging conditional expected improvement over its joint latent score distribution using order-25 Gauss–Hermite quadrature in each of two dimensions.

For both Matérn arms, retain issue 25's complete grid of composition lengths and diagonal noise ratios, observed-only profile likelihood and separable score covariance. Refit these parameters on each arm's measured observations. Use the same Matérn 5/2 property GP as fixed ridge, training on composition and the measured PCA scores from the arm's own observations. The two Matérn decision rules differ in how they use the predicted score distribution. On identical histories the fit is the same. Differences in subsequent histories are part of an adaptive policy's effect. The first phase of the Locust run must reproduce archived fixed and tuned choices before generating the new libraries. [GP covariance and tuning](https://gaussianprocess.org/gpml/chapters/) · [Separable structure covariance](https://papers.neurips.cc/paper_files/paper/2007/hash/66368270ffd51418ec58bd793f2d9b1b-Abstract.html) · [Expected improvement](https://doi.org/10.1023/A%3A1008306431147) · [Prediction with uncertain inputs](https://papers.neurips.cc/paper_files/paper/2002/hash/f3ac63c91272f19ce97c7397825cc15f-Abstract.html)

Use the same Synthetic D generator, candidate grid, and spectra fingerprints as issue 11, with a new checked seed domain. Freeze the generator, random streams, ordered starts, eligibility and lowest-candidate-ID tie rule. Accept the first numerically valid draw in each slot. Validity requires finite nonnegative normalized spectra and phase fractions and a positive property range. Check seed disjointness from opened transfer and sequential manifests. A start seed must produce 12 distinct ordered designs. If it produces duplicates, increment its seed by eight and keep the first valid schedule, with up to 32 deterministic attempts. Only composition-grid geometry enters that check. The selection loop sees the full composition grid, then reveals property and XRD only for selected candidates. The composition-only policy uses property measurements. Candidate spectra and outcomes enter regression only once observed. The scorer uses library extrema after sequence completion.

## Scoring and decisions

Use mean normalized best-so-far simple regret over adaptive evaluations 11 through 60, in percentage points of each library's full property range. Compute paired gains within each start, then average across starts within each library and weight the eight libraries equally. Positive gain means the test policy has lower regret. Calculate descriptive paired pointwise 95% t intervals from the eight library means.

For each Matérn arm, the lower 95% gain bound must exceed zero over fixed ridge and two points over composition-only to support adoption on Synthetic D. The direct integrated-versus-mean comparison assesses variance propagation. Prefer the integrated variant for adoption only if it also clears both baselines and its lower 95% gain bound over the mean-only variant exceeds zero. An interval touching or spanning a threshold leaves that comparison inconclusive. Report performance at evaluations 20, 40, and 60 as secondary summaries and record each Matérn arm's fitted length and noise-ratio boundary counts. Record integrated versus mean-only recommendations on the integrated arm's own history as an acquisition diagnostic.

The fixed schedule has 23,040 simulated slots, comprising 3,840 charged initialization slots and 19,200 adaptive slots, and zero physical measurements. A complete campaign has 384 trajectories, one for each library, start, and policy. Finish the fixed budget without interim efficacy stopping. Any incomplete or mismatched experiment leaves adoption unresolved. This is independent validation within the Synthetic D generator family.
