# PIMA historical-model restoration replay

Does restoring the earlier PIMA trainer and composition-plus-latent MAP GP help on the same P4 histories?

- [Experiment issue #17](https://github.com/jonmui28/P4/issues/17) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/373279cfd16f40b59bff5bb984f81038) · [Frozen source](https://github.com/jonmui28/P4/tree/584140e531df253d615e157fcd58567b63b8d439/benchmarks/pima-historical-restoration)
- Locust job `177082`
- Started `2026-12-01T06:18:16Z` (UTC)
- Last replay block finished `2026-12-01T06:24:37.733334+00:00` (UTC)
- [Timestamped code archive](0017-20261201T061816Z-p4-pima-historical-restoration-v1-code.zip)

## Historical source and reproduction

[Charter](../benchmarks/pima-historical-restoration/campaigns/p4-pima-historical-restoration-v1.json) · [Protocol](../benchmarks/pima-historical-restoration/protocol.md) · [Historical numerical core](../benchmarks/pima-historical-restoration/reference_model.py) · [Worker](../benchmarks/pima-historical-restoration/historical_worker.py) · [Scorer](../benchmarks/pima-historical-restoration/score.py)

The historical oracle-ablation runner on Locust matched its notebook cell by SHA-256. The extracted core preserves the Gaussian encoders, direct composition-to-XRD loss, Product-of-Experts training, historical spectral preprocessing, AdamW schedule, and block-scaled MAP GP. The retained ungated policy uses the composition encoder mean and includes raw composition in the GP.

The historical check reproduced **12/12 first adaptive choices** from the original Synthetic D archive. Maximum absolute residuals on the previously selected candidates were 0 for the standardized GP mean and 0 for the standard deviation. The check covers the first decision from the one archived start.

## Matched P4 comparison

Compared the same held-out candidates at 10, 20, and 59 measurements across 96 histories and eight development libraries. Control scores came from the verified original issue 16 results for those exact prefixes. The historical XRD predictions were transformed back to raw, L1-normalized intensities. The replay scored 288 archived prefixes and required zero new acquisitions.

Held-out normalized XRD error was 0.341 for the restored PIMA, 0.662 for the P4 pilot, and 0.274 for PCA plus ridge.

| Model | XRD normalized RMSE | Top-decile property recall | Property RMSE | Nominal 90% coverage |
| --- | ---: | ---: | ---: | ---: |
| Restored PIMA | 0.341 | 54.4% | 11.6% | 90.9% |
| P4 pilot | 0.662 | 40.7% | 14.9% | 46.7% |
| PCA plus ridge | 0.274 | 54.8% | 11.8% | 88.5% |

XRD error is relative to the mean-spectrum reference of 1.000. Property RMSE is normalized by the library property range. Pointwise 95% intervals describe variation across eight equally weighted library means.

- XRD error reduction versus P4 **+0.321** (95% interval +0.251 to +0.392)
- XRD error reduction versus PCA **-0.067** (95% interval -0.135 to +0.001)
- Top-decile recall gain versus P4 (pp) **+13.659** (95% interval +9.544 to +17.774)
- Top-decile recall gain versus PCA (pp) **-0.472** (95% interval -3.674 to +2.730)

## Interpretation and next decision

- The comparison matched the starting data and measurement budgets. All three methods used the same 12 archived starts in each of eight development libraries, the same measured prefixes at 10, 20, and 59 points, and the same held-out candidates. The 288 forecast sets covered 42,432 candidate forecasts, with zero new acquisitions or physical measurements. The archived P4 and PCA-plus-ridge checkpoint means agree with the baselines used in the restoration comparison.
- On the original ten-point Synthetic D start with the archived inputs, configuration, and recorded seeds, all 12 first-decision checks selected the expected candidate, ID 24. The selected candidate’s GP mean and standard deviation each had zero recorded residual in every check.
- Yes. Relative to the P4 pilot, restoration reduced held-out XRD NRMSE from 0.662 to 0.341, a paired reduction of 0.321 (descriptive 95% t interval 0.251 to 0.392). True top-decile property recall rose from 40.7% to 54.4%, a gain of 13.66 percentage points (9.54 to 17.77). Both outcomes improved in every library when averaged across its matched starts and checkpoints. The intervals use the eight equally weighted library means.
- PCA plus ridge remains the benchmark. It averaged 0.274 XRD NRMSE and 54.8% recall. The restored model’s paired XRD reduction relative to PCA was −0.0672 (95% interval −0.1351 to +0.0008), and its recall gain was −0.47 percentage points (−3.67 to +2.73). Both point estimates favor PCA, but both intervals include zero. At 59 points restoration led numerically on both outcomes, with NRMSE of 0.158 versus 0.164 and recall of 79.0% versus 74.7%. PCA had lower XRD error at both earlier checkpoints.
- Restoration also improved property uncertainty estimates relative to P4. Range-scaled property RMSE was 0.116 for restoration, 0.149 for P4, and 0.118 for PCA plus ridge. In that order, nominal 90% latent-function intervals covered 90.9%, 46.7%, and 88.5% of held-out values, with mean widths of 0.347, 0.097, and 0.375. Spearman correlations between predicted standard deviation and absolute error were 0.456, 0.211, and 0.355. Restored coverage varied from 85.6% at 10 points to 96.6% at 59.
- Carry the restored PIMA model forward as a development comparator and retain PCA plus ridge. The most informative next retrospective comparison would test what the learned composition latent adds to property ranking. On the same archived prefixes and candidate pools, compare a composition-only MAP GP with the restored composition-plus-latent MAP GP, holding the trainer, seeds, fitting budget, and scoring rule fixed. Report paired recall and calibration differences by checkpoint and library alongside PCA plus ridge. This is a proposal only, with a cost of zero new measurements.

Carry restored PIMA forward as a development comparator and retain PCA plus ridge as the benchmark. Across the three matched checkpoints, restoration reduced XRD NRMSE relative to P4 by 0.321 (descriptive 95% interval 0.251 to 0.392) and raised true top-decile property recall by 13.66 percentage points (9.54 to 17.77). Both paired intervals against PCA included zero. PCA had lower XRD error at 10 and 20 points. At 59 points, restored PIMA led numerically by 0.0061 NRMSE and 4.34 recall points. The archived 30- and 40-point comparisons can show whether either advantage was already visible before 59. Training size and the remaining candidate pool change together, so the replay can locate a change in relative performance while leaving its cause unresolved.

Fill the two missing checkpoints with 192 retrospective fits of the archived restored model at 30 and 40 measured points, using the same 12 starts in each of eight libraries. Use the restoration protocol and each exact P4 prefix. Query the identical held-out candidates using composition alone and freeze predictions before scoring. Pair raw L1-normalized XRD NRMSE and true top-decile recall with the archived P4 and PCA-plus-ridge scores. Report both contrasts at all five checkpoints, averaging paired differences over starts within each library and computing descriptive pointwise 95% t intervals across the eight library means. Report 90% property interval coverage alongside width to track the shift from 85.6% coverage at 10 points to 96.6% at 59. This proposal uses archived data and requires zero acquisitions.

The restored pipeline changes the training and property model together. This result concerns held-out predictions on fixed development histories.
