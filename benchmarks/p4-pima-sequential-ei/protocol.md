# Exploratory sequential PIMA uncertainty comparison

P4 #38 stopped its confirmatory branch when the restored encoder Gaussian missed its forecast gate. The researcher authorized this separate exploratory experiment to test whether that frozen uncertainty changes sequential optimization performance. Its target is optimization regret, with no retrospective change to the calibration result.

## Data and accounting

Reuse the eight Synthetic D libraries from the #26 cohort opened in #38 and the first eight ordered archived starts. One factory replay block includes all eight libraries at a single start index. The campaign has eight replay blocks, 64 matched pairs and 128 trajectories. Each arm receives its own copy of the shared 10 starting observations and makes 10 adaptive acquisitions, yielding 2,560 arm-charged simulated slots, including 1,280 adaptive selections. Archived values and spectra are revealed to a policy only at its own measured candidates. No fresh libraries, holdback libraries or physical measurements are used.

## Policies

Both arms rebuild the restored PIMA and MAP block-scaled property GP from their own data after each measurement. The historical property GP uses measured composition and its composition-encoder mean coordinates. A candidate supplies only composition at query time. Sorting the eligible IDs fixes the tie order and a common seed schedule fixes the training randomness on common histories. There is no tuning after examining regret.

- Mean-only EI plugs the conditional latent mean into the property GP.
- Integrated EI averages conditional property GP EI over the composition encoder's two-dimensional diagonal Gaussian. Freeze the exact #38 development scales of 4.505984635732057 and 5.43009827234189, interpolate log multiplier by observation count between 10 and 20 and apply it to encoder variance. Transform the resulting Gaussian into the measured-only standardized coordinates used by the property GP. The incumbent is the best observed property under each arm.

Evaluate tensor Gauss–Hermite 25 and 15. If the selected candidate differs or the maximum EI difference across candidates exceeds 0.005 standardized property units, choose by order 61 and check against order 41. Record all final-order disagreements and count those where the high-order score loss exceeds 0.002. If any material disagreement remains, report it explicitly as a numerical sensitivity. Check reproduction of a #17 historical mean-only forecast in every start block before measuring that block. Require a zero-latent-variance test to reproduce the mean-only numerical EI for every paired start.

## Outcomes

Primary outcome is paired mean-only regret minus integrated regret after 20 observations. Regret is the archive maximum less the best property measured by the policy, scaled to percentage points of that library's full property range. Average starts within each library, then average library means equally. Calculate a descriptive paired 95% t interval over the eight library means. Show the full iteration curve from 10 through 20 observations, per-library endpoint effects, divergence between trajectories, and the difference between the acquisition rules on the integrated arm's history. Finish at the fixed budget.

The result applies to the tested frozen policies on these previously used libraries. It does not adjudicate the empirical value of XRD or confirm transfer to other landscapes. A follow-up remains advisory.

[P4 #17](https://github.com/jonmui28/P4/issues/17) · [P4 #26](https://github.com/jonmui28/P4/issues/26) · [P4 #38](https://github.com/jonmui28/P4/issues/38)
