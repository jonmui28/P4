# NbVMnO integrated EI and XRD pairing

The researcher directed the factory to investigate integrated expected improvement (EI) as a way to use uncertainty in predicted XRD structure. The factory experiment designer and reviewer specified and checked a matched adaptive replay. This is a researcher-guided factory experiment.

## Dataset and budget

Use the 300-candidate NbVMnO measured bandgap archive pinned in #27 and #32. Reuse the first 24 ordered starts from #32 and the first 20 observations of its existing composition-only trajectory for each start. Verify the archive checksum, candidate IDs, observed properties, and shared starts. Twelve factory replay blocks each contain two starts. Each start supports five 20-observation trajectories. The 2,400 retrospective slots include 1,200 starting observations counted by arm, 960 newly computed adaptive PIMA decisions, and 240 previously archived composition-only selections. No physical acquisitions are required.

## Adaptive policies

Cross two training conditions (intact XRD and shuffled XRD) with two acquisition rules (mean-only EI and integrated EI). A fifth archived policy is composition-only BO. Give all policies the same ten starting observations and ten adaptive selections. PIMA and the MAP composition-plus-latent property GP are refit on each PIMA arm's own measured data. Each candidate supplies only its three composition fractions before acquisition. Property and raw XRD are revealed from the archive after selection. Reuse the frozen #39 training and scoring recipe and adjust the model's spectral input and decoder width to the archive's 2,082 channels. There is no tuning on NbVMnO.

The shuffled arms transform the same acquired spectra used in the intact design, after a seeded derangement of spectra within their own observed candidate IDs. Derange again at each refit. Composition-property pairings stay intact. Identical histories use identical shuffles and PIMA training seeds within the pair of shuffled arms. Record and verify all shuffle sources. The candidate sort order determines the tie rule.

Integrated EI evaluates the property GP over the two-dimensional composition-encoder Gaussian. Transfer the #39 variance multipliers of 4.505984635732057 and 5.43009827234189 at observations 10 and 20 and interpolate on the log scale. The scales are frozen policy settings. Retain the exact #39 zero-width check and adaptive 15/25 then 41/61 Gauss–Hermite checks. Record final-order disagreements and consider an EI score gap greater than 0.002 standardized property units material. A nonfinite result or failed parity or provenance check blocks certification. A finite high-order disagreement is reported as a sensitivity of the frozen policy.

## Outcomes

The primary outcome is the mean paired observation-20 interaction: (intact mean-only regret minus intact integrated regret) minus (shuffled mean-only regret minus shuffled integrated regret). Positive values indicate a greater benefit from integration with correctly paired XRD. Regret is the archive maximum minus the best observed bandgap as a percentage of the full archived range. Report all 24 start-level contrasts, both simple integration effects, comparison with archived composition-only BO, per-arm optimum hits, and the full five-arm regret curve. Use 20,000 paired percentile bootstrap resamples of whole starts with seed 32039. Intervals describe variation across reused starts on one archive. Complete the fixed budget and withhold the primary estimate if any required block fails.

The factorial comparison evaluates whether the integration effect depends on correct XRD pairing in this policy and library. The experiment does not validate covariance calibration, generalization to other experimental libraries, or a physical mechanism in the material.

[P4 #32 measured pairing](https://github.com/jonmui28/P4/issues/32) · [P4 #38 calibration](https://github.com/jonmui28/P4/issues/38) · [P4 #39 sequential PIMA](https://github.com/jonmui28/P4/issues/39)
