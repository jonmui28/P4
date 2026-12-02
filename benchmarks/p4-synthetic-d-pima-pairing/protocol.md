# Synthetic D counterpart of the NbVMnO pairing experiment

The researcher requested the two shuffled PIMA policies needed to complete the Synthetic D counterpart of #40. Reuse the three verified controls from #39 and #26. Run the experiment on Locust, log the outcome in MLflow, and publish the numbered P4 report.

## Matching and accounting

Use all eight Synthetic D libraries from #39 and the first eight ordered archived starts per library. Each arm has ten shared initial observations and ten adaptive selections. The two new shuffled arms contribute 128 complete trajectories and 1,280 new simulated decisions. The archived intact PIMA and composition-only arms contribute 192 complete trajectories. The full five-arm comparison accounts for 6,400 observation slots across 320 trajectories, counting initialization separately by arm. No new physical measurements are required.

## Policies

Reuse #39's exact Synthetic D input archive, composition preprocessing, PIMA architecture, training seeds, property GP and acquisition implementation. Freeze the latent variance scales at 4.505984635732057 after 10 observations and 5.43009827234189 at 20 and interpolate on the log scale for intermediate checkpoints. The new mean-only and integrated arms use the same observed-data derangement from #40. Derangement uses a separate deterministic seed based on the original start index and ordered observed IDs. The two arms get identical shuffles on identical histories. XRD changes pairing only after a candidate has been measured, and composition–property assignments stay intact.

At every update refit each arm's own observed data. The frozen query code takes only composition before selection. Reuse #39's zero-width parity and orders 15/25 and 41/61 integration checks. Record any final-order disagreements and the higher-order EI loss relative to the alternate choice. A loss greater than 0.002 standardized property units meets the prespecified numerical-sensitivity threshold. Validate every archive hash, starting candidate ID, carried-forward path and measured-only derangement. Stop at eight blocks and withhold factorial conclusions if any required block or integrity check fails.

## Outcomes

Primary outcome is the observation-20 difference between the intact-XRD integration gain and the shuffled-XRD integration gain, where a gain is mean-only regret minus integrated regret. Regret is the archive maximum less the best measured property, divided by the full library property range and multiplied by 100. Average eight starts within each library, then weight the eight library means equally. Report descriptive paired 95% t intervals across library means and all library-level contrasts. Report the five policy curves, both simple gains, reference comparisons and numerical sensitivities.

Show #40's verified endpoint using the same horizon and normalization for that archive. #40 reports bootstrap intervals across matched starts on one measured library. #41 reports descriptive intervals across synthetic libraries. The comparison describes these two cohorts under the tested policies. No pooled interaction or generalization claim is planned.

[Synthetic PIMA #39](https://github.com/jonmui28/P4/issues/39) · [Synthetic composition-only archive #26](https://github.com/jonmui28/P4/issues/26) · [NbVMnO pairing experiment #40](https://github.com/jonmui28/P4/issues/40)
