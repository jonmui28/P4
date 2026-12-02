# P4 experiment #38 · Restored PIMA latent calibration

The rescaled encoder forecast missed the prespecified calibration gate for advancing to a sequential integrated-EI comparison.

- Locust Slurm job 179500. Replay started at 2026-12-02T16:08:51Z.
- 384 held-out forecast sets and 192 reproduced mean-EI choices. Zero new acquisitions or physical measurements.
- [Experiment #38](https://github.com/jonmui28/P4/issues/38) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/13c203fb5bd640c79afcfd5e15e7ab30) · [Timestamped code archive](0038-20261202T160851Z-p4-pima-latent-calibration-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/1e35b6540721b9101aa66665de04939dfc16f83d/benchmarks/p4-pima-latent-calibration)

## Question and design

Can the composition encoder's uncertainty describe the XRD-derived latent for an unmeasured candidate? Restore the #17 numerical core on observed-only histories at 10 and 20 points. The held-out XRD encoder mean comes from the same fit and its observed-only spectral preprocessing. Each candidate forecast is sealed before its spectrum is encoded for comparison.

Fit a scalar variance multiplier for PIMA and a spherical residual variance for the linear-ridge latent baseline on the eight #17 libraries. Evaluate both frozen calibrations on the eight disjoint #26 libraries. Each checkpoint has 96 matched prefixes per cohort. Starts are weighted equally within each library, and the eight library means receive equal weight.

The factory plan reviewer marked the protocol **ready** after checking the replay-block budget, archive row manifest, and per-library coverage and bias criteria.

[Protocol](../benchmarks/p4-pima-latent-calibration/protocol.md) · [Restored PIMA #17](https://github.com/jonmui28/P4/issues/17) · [Validation cohort #26](https://github.com/jonmui28/P4/issues/26)

## Held-out results

Lower negative log likelihood (NLL) and normalized root mean squared error (RMSE) are better. Coverage is the share of held-out XRD-view means within the forecast ellipse. The primary comparison is ridge NLL minus calibrated PIMA NLL, in nats per joint latent forecast.

| Observed points | Forecast | NLL (nats) | 50% coverage | 90% coverage |
| ---: | --- | ---: | ---: | ---: |
| 10 | Raw PIMA | 5.568 | 39.4% | 62.7% |
| 10 | Rescaled PIMA | 3.127 | 68.5% | 88.3% |
| 10 | Linear ridge | 2.807 | 56.2% | 89.2% |
| 20 | Raw PIMA | 5.914 | 44.6% | 66.1% |
| 20 | Rescaled PIMA | 3.213 | 75.4% | 91.8% |
| 20 | Linear ridge | 2.806 | 49.1% | 89.3% |

| Observed points | Variance multiplier | PIMA / ridge latent RMSE | NLL gain over ridge [95% interval] | Gate |
| ---: | ---: | ---: | ---: | --- |
| 10 | 4.506 | 0.551 / 0.650 | -0.320 [-0.473, -0.166] | Missed |
| 20 | 5.430 | 0.548 / 0.686 | -0.408 [-0.952, +0.137] | Missed |

Intervals are descriptive paired t intervals over eight library means.

- At 10 observations, 0/8 libraries had positive log-score gains over ridge, 5/8 met the bias limit, and 2/8 and 8/8 met the per-library coverage tolerances at 50% and 90%.
- At 20 observations, 0/8 libraries had positive log-score gains over ridge, 7/8 met the bias limit, and 0/8 and 8/8 met the per-library coverage tolerances at 50% and 90%.

## Interpretation

The encoder mean had lower normalized latent RMSE than linear ridge at both checkpoints. The raw PIMA forecast undercovered at the 90% level, and scalar rescaling brought that coverage close to nominal. Rescaling made the 50% regions cover too often, and the calibrated PIMA log score trailed ridge on every validation library at both checkpoints. This separates mean error from the quality of the candidate distribution.

The scalar changes the width of the latent prediction regions. Forecast centers remain the same. The audit measures agreement with a learned XRD-view coordinate on the held-out archive rows. Whether marginalizing that distribution improves BO requires an adaptive comparison.

The sequential integrated-EI comparison was held at the calibration gate for this uncertainty model.

The per-prefix metrics and full checkpoint summaries are available in the MLflow campaign_summary folder. The factory plan review is under factory_plan_review.

## Factory follow-up

The results analyst and next-step proposer recommend keeping mean-only EI as the reference and stopping the integrated-EI branch for this covariance. The proposed residual audit would use the saved forecasts to check whether a few extreme errors dominate the variance multiplier or whether errors vary systematically with the predicted variance or latent direction. The audit is a proposal and would use zero new acquisitions. The role outputs and evidence are archived under factory_follow_up in MLflow.
