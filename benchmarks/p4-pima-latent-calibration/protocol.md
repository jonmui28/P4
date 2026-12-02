# P4 restored-PIMA latent calibration

## Question

Does the composition-view Gaussian from the restored PIMA encoder forecast a measured-XRD latent well enough to justify testing integrated expected improvement (EI)?

## Replay

Use 12 retrospective blocks, one per matched start index. Each block uses the eight #17 libraries and eight disjoint #26 validation libraries, both at observed histories of 10 and 20 points. This gives 384 forecast sets with 167 or 157 eligible candidates per set respectively. There are zero new acquisitions or physical measurements. Pin library IDs and exact observed and held-out row IDs in `runs/input/replay-rows.json`. Library means, with starts weighted equally within library, are the units of inference. Candidate counts are constant within each checkpoint, so equal-library pooled coverage equals candidate-start-weighted coverage at that checkpoint. The candidate pool is closed and histories overlap within library.

Fit the original #17 restored PIMA code with the frozen configuration on the observed spectra and properties only. Require exact equality to #17 in candidate order and EI choices and numerical parity of every archived conditional property GP mean and standard deviation within absolute tolerance 1e-8 plus relative tolerance 1e-6. Refit on the #26 library prefixes using the same settings and numerical seed rule. Save eligible IDs, composition-view latent means and diagonal variances, observed-row scale, seed and fitted encoder digest. Seal the forecast before computing the target. The target is the held-out spectrum's XRD-encoder mean using that same fit and its measured-only spectral scaling. The target is a learned coordinate, and this calibration concerns that coordinate.

The reference uses a linear ridge mean from standardized composition to the observed XRD-encoder means, with penalty one in the sum-of-squares objective and an unpenalized intercept. Estimate a spherical residual variance on development only. Fit one scalar per checkpoint to multiply the PIMA variances. Minimize equal-library mean negative Gaussian log likelihood on the development residuals. The scalar leaves the forecast mean and relative covariance unchanged. Apply both frozen estimates to disjoint libraries. Use a variance floor of 1e-8 and record floor use.

## Outcomes and decision

Report negative log likelihood, joint 50% and 90% ellipse coverage, normalized latent point RMSE and mean-bias norm. Calculate the norm of the mean residual separately in each prefix after spherical whitening by the baseline variance. Average those magnitudes over starts within library to prevent signs or refit orientations from cancelling. Normalized RMSE uses the empirical standard deviation of the observed XRD latent coordinates with the same 0.05 floor as restored PIMA. Score candidate distributions on identical held-out rows. Aggregate candidates within prefix and starts within library before forming descriptive paired 95% t intervals across eight libraries.

At both checkpoints require each of the following on validation.

- The rescaled model gains at least 0.10 nats per candidate over the probabilistic ridge baseline, with a positive gain in at least seven libraries.
- Equal-library coverage is within 10 percentage points of each nominal level. For each level, at least seven libraries have coverage no more than 15 points from nominal.
- The whitened mean-bias norm is no greater than 0.35 in at least seven libraries.

Failure at either checkpoint stops the sequential branch for this calibrated distribution. A passing result supports a separate archived-only comparison, with additional disjoint libraries, of mean-only and integrated EI. Both policies would refit the encoder on their own observed data and re-encode all observed spectra in the current coordinates before refitting the same composition-plus-XRD-latent property GP. Unmeasured candidates would be queried from composition alone. The comparison would maximize the simulated property `y` and use ten shared starting points and ten additional selections with a primary endpoint of best-so-far regret relative to the known archive optimum at 20. The twelve-block replay budget covers calibration.

[Restored PIMA #17](https://github.com/jonmui28/P4/issues/17) · [Disjoint Synthetic D cohort #26](https://github.com/jonmui28/P4/issues/26)
