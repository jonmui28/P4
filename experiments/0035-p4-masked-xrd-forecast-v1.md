# P4 experiment #35 · Masked XRD forecast replay on Nb–V–Mn–O

The observed-only spectrum forecast did not clear the retention rule. Actual XRD reduced regret on the same histories by 3.04 points versus composition-only. Forecast XRD's gain was 0.62 points, with a paired interval spanning zero. The loss relative to actual XRD was concentrated in a few early decisions.

- Locust Slurm job 178745. The replay block ran on 2026-12-02 from 04:41:18 to 04:41:21 UTC.
- 48 archived prefixes from 24 starts on one measured library. Zero new measurements or property-GP refits.
- [Experiment #35](https://github.com/jonmui28/P4/issues/35) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/e19f65d679e649ef9701238a37093519) · [Timestamped code archive](0035-20261202T044118Z-p4-masked-xrd-forecast-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/08d495669027d37a2654ebf78c3e2c24bfbc0dc3/benchmarks/p4-masked-xrd-forecast)

## Hypothesis and design

Experiment #34 used actual candidate spectra in an additive property GP. This test asks whether forecasts made from available observations can preserve that one-step advantage. Restore the same composition-only GP and additive GP state for each of the 48 prefixes. The two additive arms differ only in their query spectra. They share the composition covariance, XRD weight and length, pool, incumbent, expected improvement and tie rule.

Forecast spectra by Gaussian-weighted averaging of observed square-root intensities in composition space. Select the bandwidth by leave-one-out squared Hellinger loss on the observed spectra and normalize the resulting vector to unit norm. Save forecast mixtures, modeled property means, standard deviations and decisions before evaluation. Score actual candidate XRD in the same GP, then join archived properties. The scorer reproduced the baseline and actual-XRD choices, regret and ranking metrics from #34 for all 48 histories. It also reproduced every sealed forecast choice.

[Protocol and decision rule](../benchmarks/p4-masked-xrd-forecast/protocol.md) · [Executable charter](../benchmarks/p4-masked-xrd-forecast/campaigns/p4-masked-xrd-forecast-v1.json) · [Actual-XRD replay #34](0034-p4-actual-xrd-additive-v1.md)

## Results

Next-choice regret is measured in percentage points of the full library property range. Lower is better. Pointwise 95% t intervals use the 24 matched starts, combining both checkpoints within each start for pooled effects.

| Checkpoint | Composition-only regret | Actual-XRD regret | Forecast-XRD regret |
| --- | ---: | ---: | ---: |
| Pooled | 51.46 | 48.42 | 50.85 |
| 10 observations | 49.96 | 43.97 | 48.60 |
| 20 observations | 52.97 | 52.88 | 53.09 |

Positive gain means lower regret than composition-only. Positive forecast loss means higher regret than actual XRD.

| Checkpoint | Actual-XRD gain | Forecast-XRD gain | Forecast loss versus actual |
| --- | ---: | ---: | ---: |
| Pooled | +3.04 [0.16, 5.92] | +0.62 [−1.89, 3.12] | +2.42 [−0.30, 5.15] |
| 10 observations | +5.99 [0.18, 11.79] | +1.35 [−3.26, 5.97] | +4.63 [−0.74, 10.01] |
| 20 observations | +0.09 [−0.38, 0.57] | −0.12 [−1.25, 1.02] | +0.21 [−0.88, 1.30] |

The prespecified retention rule required evidence of a gain over composition alone and an upper interval bound below 2 points of loss versus actual XRD. Both requirements were unmet. At 10 observations the forecast arm placed the best remaining candidate higher by GP mean than actual XRD, averaging rank 47.58 versus 62.00. That ranking improvement did not carry through to the choice made by expected improvement.

## Where the decisions changed

Forecasting changed 8 of 48 next choices relative to actual XRD. Two changes improved the selected property and six worsened it. The GP assigned a nonzero XRD weight on 22 prefixes. Mean held-out Hellinger RMSE was 0.1914 overall and 0.2065 in the true property top decile. This describes spectral prediction difficulty. It does not establish a causal relationship with individual misses.

The three largest losses all occurred at 10 observations. In two starts, actual XRD selected candidate 236 (2.28712 eV), while forecast XRD selected candidate 132 (1.94538 eV). The other large loss replaced candidate 113 (1.98375 eV) with candidate 201 (1.73175 eV). The per-prefix data record spectral covariance errors and the expected-improvement margin between the two choices. These few switches account for most of the pooled regret penalty.

## Interpretation

The tested forecast left most of the actual-XRD gain unrecovered in the point estimate. The uncertainty intervals also allow a small loss or some benefit from the forecast. The important diagnostic is how the forecast changes the property model’s similarity to observed specimens at candidates near the acquisition maximum. The fixed-history results leave open performance with another forecaster, across a full optimization trajectory, or on an independent library.

The factory results analyst and next-step proposer recommend tracing candidate-to-observation XRD kernel similarities through the frozen GP mean and variance to EI on all 24 early histories, including the 20 whose choices stayed the same. Compare the repeated 236-to-132 reversals with the other switches and the score margins in unchanged histories. This would help distinguish systematic distortion of useful similarities from cases where small EI shifts reverse a close decision and the chosen specimens have very different archived properties. The proposal and switch diagnostics are in MLflow under `factory_follow_up`.
