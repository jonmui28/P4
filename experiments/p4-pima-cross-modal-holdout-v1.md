# PIMA held-out cross-modal diagnostic

Can the composition view predict XRD for unseen candidates, and how useful are the same models’ property rankings and GP uncertainty?

- [Experiment issue #16](https://github.com/jonmui28/P4/issues/16) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/0e1b4a538dfe4f8585277cd3656b21b7) · [Frozen source](https://github.com/jonmui28/P4/tree/c067e940c5ecdcd8955f0481162d522d63acab13/benchmarks/pima-cross-modal-holdout)
- Locust job `177064`
- Started `2026-12-01T05:52:50Z` (UTC)
- Last replay block finished `2026-12-01T05:53:46.757338+00:00` (UTC)
- [Timestamped code archive](0016-20261201T055250Z-p4-pima-cross-modal-holdout-v1-code.zip)

## Design

[Charter](../benchmarks/pima-cross-modal-holdout/campaigns/p4-pima-cross-modal-holdout-v1.json) · [Protocol](../benchmarks/pima-cross-modal-holdout/protocol.md) · [Worker](../benchmarks/pima-cross-modal-holdout/measurement.py) · [Scorer](../benchmarks/pima-cross-modal-holdout/score.py)

The reviewer verified the scoring boundary. Before scoring, the worker sealed forecasts for all unmeasured candidates at all five checkpoints on each of 96 archived histories. All 1,440 greedy choices and 2,880 candidate-level GP mean and standard-deviation references reproduced. Evaluator-only spectra and property truth entered scoring after predictions were recorded.

This replay covered 480 prefix sets and 69,696 candidate forecasts per property model, with zero new acquisitions and zero physical measurements. Intervals are descriptive across eight opened Synthetic D libraries.

## Held-out XRD prediction

Normalized held-out XRD error was 0.661 for composition-to-XRD PIMA and 0.257 for PCA plus ridge. The prefix-mean reference is 1.000.

| Model or reference | XRD normalized RMSE | Descriptive 95% interval |
| --- | ---: | ---: |
| PIMA composition view | 0.661 | 0.612 to 0.711 |
| PCA plus ridge | 0.257 | 0.209 to 0.306 |
| Evaluator-only XRD encoder and decoder | 0.370 | 0.339 to 0.401 |

The matched PCA-minus-PIMA XRD error difference was **-0.404** (95% interval -0.459 to -0.349). A negative difference favors PCA plus ridge.
The evaluator-only decoder received the actual held-out spectrum. The matched PIMA composition minus XRD-only error difference was **+0.292**.

PCA plus ridge had lower mean XRD error at all five checkpoints. Its error changed from 0.342 at 10 observations to 0.164 at 59, while PIMA changed from 0.671 to 0.650.

## Property ranking and GP uncertainty

Random top-decile recall averaged 10.2%. Coverage is the fraction of noiseless property values inside the nominal 90% GP band. Width and property RMSE are percentages of the library property range.

| Model | Top-decile recall | Property RMSE | 90% coverage | Mean interval width | Uncertainty-error Spearman rho |
| --- | ---: | ---: | ---: | ---: | ---: |
| Paired PIMA | 43.0% | 13.9% | 47.4% | 9.2% | 0.147 |
| Masked PIMA | 42.4% | 13.9% | 50.2% | 11.1% | 0.210 |
| PCA plus ridge | 60.3% | 10.5% | 90.4% | 38.8% | 0.320 |

## Interpretation and next decision

- The comparison used the same observed compositions, seeds, preprocessing, and measurement budget for each method. Five fixed prefixes from each of 96 archived histories yielded 480 held-out prediction sets and 69,696 candidate forecasts per model, with zero new acquisitions or physical measurements. The replay matched all 1,440 archived greedy candidate IDs and reproduced GP means and standard deviations at all 2,880 archived greedy and expected-improvement references within the specified 1e-12 tolerances. The intervals below are descriptive pointwise 95% t intervals across eight equally weighted library means, after averaging prefixes within histories and starts within libraries.
- The results support a bottleneck in how paired PIMA maps composition to XRD. Its normalized XRD RMSE of 0.661 beat the prefix-mean benchmark of 1, so composition carried useful spectral information. PCA plus ridge extracted more of it from the same inputs, scoring 0.257. The matched PCA-minus-PIMA difference was −0.404 [−0.459, −0.349], with lower error for PCA in every library and at every checkpoint.
- When the evaluator supplied each true held-out spectrum to PIMA’s XRD encoder, the same decoder achieved 0.370 normalized RMSE. Supplying the spectrum reduced error by 0.292 [0.266, 0.317] relative to decoding from composition. This shows that the fitted spectral branch can reconstruct substantially better when it receives spectral information. That input was available only for diagnostic scoring.
- Paired PIMA recovered 43.0% of the true property top decile, masked PIMA 42.4%, and PCA 60.3%, against 10.2% expected at random. All 480 pools required a ranking choice. Paired PIMA’s matched recall difference was +0.6 percentage points versus masked PIMA [−2.0, +3.3] and −17.3 points versus PCA [−22.1, −12.4]. Property RMSE as a fraction of the library range was 0.139 for each PIMA model and 0.105 for PCA.
- Paired PIMA’s nominal 90% GP bands covered 47.4% of held-out targets, masked PIMA’s covered 50.2%, and PCA’s covered 90.4%. Their mean widths were 9.2%, 11.1%, and 38.8% of the library property range, respectively. Spearman correlations between GP standard deviation and absolute error were 0.147, 0.210, and 0.320 in the same order. All 480 correlations per model were defined. Paired PIMA’s correlation fell from 0.461 at 10 observations to −0.055 at 59.
- The single most informative follow-up is a matched replay that directly trains PIMA’s composition-to-XRD pathway on the observed prefix spectra. Keep the fitted XRD decoder fixed to isolate the change in the composition pathway. Reuse the starts, seeds, preprocessing, and budgets, seal composition-only predictions before scoring, and measure how much of the 0.404 RMSE gap to PCA closes. This tests a specific explanation with zero new measurements. An acquisition-policy change would answer a different question, and the existing fixed-prefix replays show little reason to prioritize it: paired PIMA trailed PCA under greedy selection, and expected improvement scored 13.1 percentage points below greedy selection for paired PIMA.

The results support a bottleneck in PIMA’s composition-to-XRD pathway. From composition alone, paired PIMA achieved normalized XRD RMSE of 0.661, beating the prefix-mean benchmark of 1. PCA plus ridge reached 0.257 on the same inputs and had lower error in every library and at every checkpoint. The same PIMA decoder reached 0.370 when its encoder received the true held-out spectrum. That diagnostic leaves open whether the composition encoder loses spectral information or encodes it in coordinates the decoder uses poorly. Direct supervision tests how much of the 0.404 gap to PCA can be recovered with the decoder fixed.

Replay all 96 archived histories at 10, 20, 30, 40, and 59 observations, reusing the original starts, seeds, and prefix-only preprocessing. At each prefix, reproduce the paired PIMA fit, freeze its XRD decoder, and fine-tune only the composition encoder to minimize squared error against the observed prefix spectra. Fix the training schedule before scoring. Refit the same property GP on the updated composition coordinates and prefix labels. Seal composition-only predictions for all 480 held-out pools before evaluator access to their spectra or properties. Report the matched reduction in normalized XRD RMSE from paired PIMA and the remaining gap to PCA plus ridge, using the original prefix-mean denominator. Report training error and top-decile recall as secondary outcomes. Average prefixes within histories and starts within libraries, then report descriptive 95% t intervals across the eight equally weighted development libraries. The replay requires zero new acquisitions or physical measurements.

The held-out comparisons evaluate new candidates within each archived library. Independent transfer and sequential optimization performance require separate data and designs.
