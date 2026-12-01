# P4 PCA structure uncertainty replay

Does accounting for uncertainty in a candidate's predicted XRD structure improve the next expected-improvement choice?

- [Experiment issue #23](https://github.com/jonmui28/P4/issues/23) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/2fb88ca553b54b20ae27f0d9a3569f73) · [Frozen source](https://github.com/jonmui28/P4/tree/d695cee81c5d620e38a309fc7176bc0e848bb3c6/benchmarks/pca-structure-uncertainty)
- Locust job 177287
- Started 2026-12-01T10:40:00Z (UTC)
- Last replay block finished 2026-12-01T10:40:32.472359+00:00 (UTC)
- [Timestamped code archive](0023-20261201T104000Z-p4-pca-structure-uncertainty-v1-code.zip)

## Design

Use 192 matched prefixes from 96 archived starts across eight opened Synthetic D libraries. Both policies use the same observed rows at 10 or 20 observations, two-component PCA, property GP, measured incumbent and candidate pool. Choices were locked before scoring with held-out spectra and properties. There were zero new simulated acquisitions and zero physical measurements.

The first-stage GP shares the ridge predictor's centered RBF kernel and noise ratio, giving identical predicted score means within the verified tolerance. A separable two-output covariance estimated from observed scores permits correlation between the two PCA coordinates. This is a plug-in estimate conditional on the frozen kernel and mean. [Rasmussen and Williams on GP predictions](https://gaussianprocess.org/gpml/chapters/RW2.pdf) · [Kanagawa et al. on GP and ridge equivalence](https://arxiv.org/abs/1807.02582) · [Bonilla et al. on separable multitask covariance](https://papers.neurips.cc/paper_files/paper/2007/hash/66368270ffd51418ec58bd793f2d9b1b-Abstract.html)

The baseline evaluates expected improvement (EI) at the score means. The alternative averages the property GP's conditional EI under the two-dimensional score distribution using 25-point Gauss–Hermite quadrature per dimension. Order 15 provides a numerical sensitivity check. [Jones et al. on EI](https://doi.org/10.1023/A%3A1008306431147) · [Girard et al. on prediction with uncertain inputs](https://papers.neurips.cc/paper_files/paper/2002/hash/f3ac63c91272f19ce97c7397825cc15f-Abstract.html) · [Frozen protocol](../benchmarks/pca-structure-uncertainty/protocol.md) · [Charter](../benchmarks/pca-structure-uncertainty/campaigns/p4-pca-structure-uncertainty-v1.json)

## Results

Integrating structure uncertainty gave an inconclusive one-step regret result.

One-step regret is the gap to the best eligible property value, scaled to percentage points of the full library range. Positive gain means lower regret under integrated EI. The 95% intervals are descriptive across eight equally weighted library means. Regret-gain intervals use paired contrasts.

| Metric | Mean | 95% interval |
| --- | ---: | ---: |
| Ridge mean regret (pp) | 40.92 | 33.52 to 48.33 |
| Integrated EI regret (pp) | 41.65 | 33.66 to 49.63 |
| Primary regret gain over ridge (pp) | -0.72 | -1.65 to 0.21 |
| Regret gain at quadrature order 15 (pp) | -0.72 | -1.65 to 0.21 |
| Empirical joint structure coverage at nominal 90% (%) | 44.95 | 42.53 to 47.37 |
| Regret gain at 10 observations (pp) | -0.01 | -0.56 to 0.53 |
| Regret gain at 20 observations (pp) | -1.43 | -3.09 to 0.23 |

Integrating structure uncertainty changed 22 of 192 selections. It lowered regret on 10 prefixes and raised it on 12. The two quadrature orders agreed on 192 choices. The largest absolute structure mean discrepancy from ridge was 5.71e-13 on the normalized PCA scale.

## Interpretation and next decision

The prespecified decision uses the paired interval for regret gain. The interval includes zero. Retain the existing PCA-plus-ridge policy as the P4 comparator.

The nominal 90% joint score regions contained 44.9% of held-out score pairs. This undercoverage shows that the fitted distribution did a poor job of representing held-out score uncertainty. The coverage result alone cannot distinguish biased score means from an inadequate covariance. A follow-up would first need to establish that the structure uncertainty is calibrated on held-out data.

The replay evaluates one-step choices under a plug-in score distribution on fixed histories. The calibration check concerns the joint structure scores, and sequential optimization remains a separate question. The complete numerical results and the factory review records are available with the MLflow artifacts.
