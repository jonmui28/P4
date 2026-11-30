# Fresh Synthetic D sequential pairing

## Question

Does correctly paired measured XRD add a practically meaningful benefit to a full adaptive trajectory on fresh Synthetic D libraries? Does that benefit depend on pairing spectra with the correct observed compositions?

## Frozen design

Use eight independently seeded draws from the original Synthetic D transfer generator on the pinned 177-candidate grid and 281 channels. Do not choose libraries using their optimizer results, landscape shape, property ranks, estimated XRD advantage, or the opened holdback. Use the first numerically valid draw in each slot, with a maximum of 32 attempts. A valid draw has finite, nonnegative normalized phase and spectral arrays, finite simulated properties, and a nonzero property range so the prespecified endpoint is defined. Record all attempts. Derive phase and property seeds from distinct SHA-256 labels and check uniqueness against the original and qualified transfer manifests. Fit no model during staging.

For each library, generate 12 distinct ordered ten-candidate maximin starts from composition alone. Use independent library start streams and share the full start within each triplet of policies. Each policy then chooses 50 new candidates without replacement using its own observations. Each property observation counts as one scheduled slot. Each XRD arm receives the measured spectrum of its queried candidate, so spectrum and property budgets match where applicable. There are 2,880 initialization and 14,400 adaptive slots, for 17,280 virtual slots and zero physical measurements.

The composition-only policy and intact two-component PCA policy use the exact Stage 1 implementation applied in the frozen holdback, including GP fitting, the acquisition rule, seed label 100, and tie handling. At each update of the shuffled arm, fit the PCA encoder to that arm's observed spectra. Match only those spectra to observed compositions using a fresh rejection-sampled uniform derangement of canonically sorted observed candidate IDs. Use PCG64 seeded with a NumPy SeedSequence keyed by shuffle root, library slot, start index, and count of observations. Keep composition–property pairs intact. Restore original spectrum identities before generating each new derangement. Pass the reassigned spectra to the coordinate predictor and property GP. The scorer verifies every assignment, including exclusion of the original pairing. Run all three arms on Locust with one numerical-library thread.

The selection loop receives only queried property and spectrum values in model fitting and full candidate compositions for scoring acquisition. The evaluator uses the full per-library property range and maximum exclusively after trajectory generation. All candidate spectra and properties are generated as simulator truth and cost zero campaign slots until queried by a policy. No interim efficacy stopping is used.

## Analysis and decision

For each library, policy, and start, take the mean normalized best-so-far simple regret over adaptive evaluations 11–60. Compute comparator-minus-test differences within each start. Average the 12 differences within each library and weight the eight library means equally. Report all three contrasts with pointwise two-sided 95% Student t intervals over the eight library means (7 degrees of freedom). These intervals are conditional on the Synthetic D generator and rely on approximately normal library means. The practical margin is 0.02 of the property range in normalized-regret units, reported as two percentage points.

- Support practical utility and correct pairing when the lower bounds for intact versus composition and intact versus shuffled exceed two points and zero, respectively.
- Stop this Synthetic D policy direction when the upper bound for intact versus composition is below two points. An interval touching or crossing the practical threshold leaves practical utility unresolved.
- If practical utility is supported while the pairing interval includes zero, report the remaining attribution uncertainty. An upper pairing bound below zero favors the shuffled policy. Report shuffled versus composition as a descriptive control.

This protocol tests one synthetic generator family. No physical benefits, costs, or transfer to other families are assumed.
