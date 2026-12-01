# P4 tuned kernel ridge and structure GP replay

Does the way the structure predictor is tuned change what the optimizer measures next, and does incorporating structure uncertainty help?

- [Experiment issue #25](https://github.com/jonmui28/P4/issues/25) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/0b7b4592d93e428e80cfa53e522e5509) · [Frozen source](https://github.com/jonmui28/P4/tree/7a497b2c252dabfdd85d2c7c222c6d19404b7a0f/benchmarks/pca-tuned-ridge-gp)
- Locust job 177298
- Started 2026-12-01T11:06:55Z (UTC)
- Last replay block finished 2026-12-01T11:07:36.340507+00:00 (UTC)
- [Timestamped code archive](0025-20261201T110655Z-p4-pca-tuned-ridge-gp-v1-code.zip)

## Design

Compare 1,344 sealed selections from seven policies on the same 192 prefixes at 10 and 20 observations from 96 starts across eight opened Synthetic D libraries. Each model sees the same measured compositions, properties and XRD spectra. The two-component PCA basis, property GP trained on measured scores, eligible pool and observed incumbent are shared within each prefix. The ridge baseline reproduced the archived PCA property forecasts and one-step regret. The replay used zero new simulated acquisitions and zero physical measurements. [Protocol](../benchmarks/pca-tuned-ridge-gp/protocol.md) · [Charter](../benchmarks/pca-tuned-ridge-gp/campaigns/p4-pca-tuned-ridge-gp-v1.json)

For each kernel, both tuning methods searched the same length and diagonal-regularization grid. Ridge selected parameters by leave-one-out PCA score error, refitting PCA and normalization within each training fold. The GP selected parameters by profiled marginal likelihood under a separable two-score covariance. At identical parameters the GP and ridge means matched to numerical precision. [Rasmussen and Williams on kernels](https://gaussianprocess.org/gpml/chapters/RW4.pdf) · [Rasmussen and Williams on tuning criteria](https://gaussianprocess.org/gpml/chapters/RW5.pdf) · [Kanagawa et al. on matched GP and ridge means](https://arxiv.org/abs/1807.02582) · [Bonilla et al. on separable covariance](https://papers.neurips.cc/paper_files/paper/2007/hash/66368270ffd51418ec58bd793f2d9b1b-Abstract.html)

Mean-only expected improvement (EI) evaluates the property GP at the predicted score pair. Integrated EI averages conditional EI over the same likelihood-tuned structure distribution, with Gauss–Hermite orders 25 and 15 used for the primary choice and numerical check. [Jones et al. on EI](https://doi.org/10.1023/A%3A1008306431147) · [Girard et al. on uncertainty in predicted inputs](https://papers.neurips.cc/paper_files/paper/2002/hash/f3ac63c91272f19ce97c7397825cc15f-Abstract.html)

## Results

Matérn 3/2 likelihood-tuned GP integrated EI had the lowest mean one-step regret on the archived histories.

One-step regret is scaled to percentage points of the full library property range. An integrated arm uses the same structure forecast as its mean-only arm. Lower regret, RMSE and negative log predictive density (NLPD) are better. Calibration is reported for probabilistic score forecasts.

| Policy | Regret (pp) | PCA score RMSE | Structure NLPD (nats per pair) | Joint 90% coverage |
| --- | ---: | ---: | ---: | ---: |
| Fixed RBF ridge baseline | 40.92 | 0.170 |  |  |
| RBF CV-tuned ridge | 44.30 | 0.160 |  |  |
| RBF likelihood-tuned GP mean | 39.44 | 0.149 | 0.206 | 70.7% |
| RBF likelihood-tuned GP integrated EI | 39.49 | 0.149 | 0.206 | 70.7% |
| Matérn 3/2 CV-tuned ridge | 39.35 | 0.130 |  |  |
| Matérn 3/2 likelihood-tuned GP mean | 37.24 | 0.122 | -1.403 | 87.8% |
| Matérn 3/2 likelihood-tuned GP integrated EI | 37.24 | 0.122 | -1.403 | 87.8% |

Paired gain is comparator regret minus test regret. The descriptive pointwise 95% intervals use eight equally weighted library means.

| Prespecified within-kernel contrast | Pooled gain [95% interval] | Gain at 10 | Gain at 20 | Choices changed |
| --- | ---: | ---: | ---: | ---: |
| RBF likelihood GP mean over CV ridge | +4.87 [+1.71, +8.02] | +3.85 | +5.88 | 88/192 |
| RBF integrated EI over likelihood mean | -0.05 [-3.62, +3.51] | +2.60 | -2.71 | 36/192 |
| Matérn 3/2 likelihood GP mean over CV ridge | +2.11 [+0.72, +3.51] | +3.61 | +0.62 | 30/192 |
| Matérn 3/2 integrated EI over likelihood mean | +0.00 [-1.76, +1.77] | +0.36 | -0.35 | 27/192 |

### Comparisons to the fixed ridge baseline

| Policy | Paired gain [95% interval] |
| --- | ---: |
| RBF CV-tuned ridge | -3.38 [-6.83, +0.07] |
| RBF likelihood-tuned GP mean | +1.49 [-1.78, +4.75] |
| RBF likelihood-tuned GP integrated EI | +1.43 [-2.01, +4.88] |
| Matérn 3/2 CV-tuned ridge | +1.57 [-1.29, +4.43] |
| Matérn 3/2 likelihood-tuned GP mean | +3.68 [-0.10, +7.47] |
| Matérn 3/2 likelihood-tuned GP integrated EI | +3.69 [+0.66, +6.72] |

## Interpretation and fit diagnostics

Likelihood tuning lowered pooled regret relative to cross-validation tuning for both kernel families. The within-kernel comparisons isolate the tuning criterion because the posterior means matched at identical settings. Propagating structure uncertainty gave essentially the same pooled mean regret for each likelihood-tuned fit. For RBF the 10-observation contrast favored integration and the 20-observation point estimate reversed direction.

The integrated Matérn policy improved over the fixed ridge baseline by 3.69 points on the archived histories. Its mean-only counterpart had nearly the same average regret. The direct paired comparison between the two Matérn policies leaves the contribution of uncertainty propagation unresolved. The baseline comparison reflects the combined kernel, tuning and acquisition changes.

The Matérn likelihood fit selected the lowest noise ratio in 179 of 192 prefixes. These fitted noise ratios are constrained by the grid. The result leaves the optimum below the grid and the physical noise level unresolved.

- RBF matched the ridge means at identical parameters within 3.43e-12. The two quadrature orders agreed on 191/192 choices. The order-15 regret gain over plug-in EI was +0.12 [-3.59, +3.83].
- Matérn 3/2 matched the ridge means at identical parameters within 1.28e-13. The two quadrature orders agreed on 192/192 choices. The order-15 regret gain over plug-in EI was +0.00 [-1.76, +1.77].

| Tuning procedure | Median length | Length boundary hits low / high | Median ratio | Ratio boundary hits low / high |
| --- | ---: | ---: | ---: | ---: |
| RBF CV-tuned ridge | 0.792 | 0 / 2 | 0.1 | 21 / 123 |
| RBF likelihood-tuned GP mean | 0.500 | 0 / 0 | 0.001 | 45 / 42 |
| Matérn 3/2 CV-tuned ridge | 1.000 | 0 / 0 | 1e-05 | 111 / 26 |
| Matérn 3/2 likelihood-tuned GP mean | 0.792 | 0 / 0 | 1e-05 | 179 / 2 |

These are fixed-history next-choice comparisons on eight reused development libraries. Sequential performance and transfer to independent libraries require separate evaluation. The full per-prefix results and agent records are attached in MLflow.
