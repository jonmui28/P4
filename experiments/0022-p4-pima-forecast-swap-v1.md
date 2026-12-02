# P4 property GP mean and uncertainty replay

Did the higher XRD loss weight improve expected improvement by changing the property GP's means, its uncertainty, or both?

- [Experiment issue #22](https://github.com/jonmui28/P4/issues/22) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/3cb9b77607694aeaacafe159e520a484) · [Frozen source](https://github.com/jonmui28/P4/tree/1bdee44412a2bd86fd4a2173b1f68c847419f8d5/benchmarks/pima-forecast-swap)
- Locust job 177156
- Started 2026-12-01T08:00:30Z (UTC)
- Last replay block finished 2026-12-01T08:00:38.112397+00:00 (UTC)
- [Timestamped code archive](0022-20261201T080030Z-p4-pima-forecast-swap-v1-code.zip)

## Design

Compare the sealed restored PIMA forecasts at XRD loss weight 1.5 with the forecasts at weight 3.0 from issue 21. Cross their saved means and latent standard deviations in all four combinations. Lock each next choice under the original expected-improvement rule before using held-out synthetic truth for scoring. This produced 768 one-step selections from 192 matched forecasts at 10 and 20 observations across eight opened Synthetic D libraries. Both original pairs reproduced the archived expected-improvement choices, regret and negative log predictive density. The replay used zero new simulated acquisitions, physical measurements or model fits.

The exact archived inputs and decision procedure are described in the protocol and the two original experiment reports. [Protocol](../benchmarks/pima-forecast-swap/protocol.md) · [Charter](../benchmarks/pima-forecast-swap/campaigns/p4-pima-forecast-swap-v1.json) · [Restored PIMA](0017-p4-pima-historical-restoration-v1.md) · [Weight comparison](0021-p4-pima-xrd-weight-v1.md)

## Results

Each row is weight 3.0 minus weight 1.5 for the specified component. Lower values are better. The regret unit is a percentage point of the full library property range. NLPD is in nats per prediction. The paired pointwise 95% intervals are descriptive across eight equally weighted library means.

| Observations | Switch | Regret change [95% interval] | Overall NLPD change | Top-decile NLPD change [95% interval] | Libraries improving on both |
| ---: | --- | ---: | ---: | ---: | ---: |
| 10 | Mean, weight-1.5 SD held fixed | +3.18 [-1.11, +7.47] | -0.000 | +0.049 [-0.114, +0.213] | 2/8 |
| 10 | Mean, weight-3.0 SD held fixed | -1.12 [-7.65, +5.41] | -0.010 | -0.038 [-0.178, +0.102] | 3/8 |
| 10 | SD, weight-1.5 mean held fixed | +2.35 [-3.70, +8.40] | -0.023 | -0.317 [-0.937, +0.302] | 3/8 |
| 10 | SD, weight-3.0 mean held fixed | -1.95 [-4.72, +0.82] | -0.033 | -0.405 [-1.033, +0.223] | 3/8 |
| 10 | Original pair | +1.23 [-1.53, +4.00] | -0.033 | -0.355 [-0.903, +0.192] | 2/8 |
| 10 | Mean switch interaction with SD | -4.30 [-10.94, +2.34] | -0.010 | -0.087 [-0.160, -0.015] |  |
| 20 | Mean, weight-1.5 SD held fixed | -1.46 [-6.82, +3.89] | -0.046 | -0.289 [-0.587, +0.009] | 4/8 |
| 20 | Mean, weight-3.0 SD held fixed | -3.41 [-8.47, +1.65] | -0.036 | -0.206 [-0.428, +0.017] | 5/8 |
| 20 | SD, weight-1.5 mean held fixed | +0.33 [-1.57, +2.23] | -0.045 | -0.617 [-1.000, -0.233] | 2/8 |
| 20 | SD, weight-3.0 mean held fixed | -1.61 [-4.90, +1.67] | -0.036 | -0.534 [-0.864, -0.203] | 3/8 |
| 20 | Original pair | -3.08 [-8.51, +2.35] | -0.082 | -0.822 [-1.390, -0.254] | 5/8 |
| 20 | Mean switch interaction with SD | -1.94 [-5.11, +1.22] | +0.010 | +0.083 [+0.006, +0.161] |  |

## Interpretation and next decision

At 20 observations the original weight-3.0 pair reduced overall NLPD by 0.082 nats per prediction. The share-weighted top-decile contribution was -0.084 nats and the contribution from the rest of the pool was +0.002. Swapping the standard deviations improved top-decile NLPD with either fixed mean. Swapping the means gave the more consistent average one-step regret reduction at 20 observations, with all component regret intervals spanning zero. The original pair increased average regret at 10 observations and reduced it at 20.

The prespecified follow-up screen required lower average regret and top-decile NLPD and joint improvements in at least six libraries at the same checkpoint. The original pair reached five at 20 observations, and every component switch missed the screen. The factory results analyst and next-experiment proposer recommend stopping development of this weight variant. A sequential test still depends on the original spectral and ranking criteria.

The hybrid forecasts diagnose inputs to one-step expected improvement on archived histories. Independent libraries and a fresh evaluation would be needed to establish retraining or sequential effects. The realized top-decile log score is a descriptive subset diagnostic. Full prefix results and the factory role records are attached in MLflow.
