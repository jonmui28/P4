# P4 structure GP kernel and calibration replay

Which changes to the structure GP improve predictions of the two XRD PCA scores?

- [Experiment issue #24](https://github.com/jonmui28/P4/issues/24) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/bd55469e85894861b3e5faa22085f3b0) · [Frozen source](https://github.com/jonmui28/P4/tree/30d57e2b193dc58288bf6a6635eced5797587ff6/benchmarks/pca-structure-calibration)
- Locust job 177292
- Started 2026-12-01T10:56:01Z (UTC)
- Last replay block finished 2026-12-01T10:56:24.454727+00:00 (UTC)
- [Timestamped code archive](0024-20261201T105601Z-p4-pca-structure-calibration-v1-code.zip)

## Design

Fit all four variants to the same 192 archived prefixes from 96 starts, eight opened Synthetic D libraries and two checkpoints. The fixed RBF reproduced the original sealed predictions and 44.95% joint coverage. The scale-calibrated arm kept the baseline means and fitted one covariance multiplier by leave-one-out prediction on observed rows. Every fold refit PCA and normalization. The two length-tuned arms fit a shared composition length scale and a two-score output covariance using observed-only profiled marginal likelihood. All four used the same two-component target, separable output covariance and fixed diagonal noise ratio. The evaluator scored only after the forecasts were sealed. The replay used zero new simulated acquisitions or physical measurements. [Protocol](../benchmarks/pca-structure-calibration/protocol.md) · [Charter](../benchmarks/pca-structure-calibration/campaigns/p4-pca-structure-calibration-v1.json) · [Original replay](0023-p4-pca-structure-uncertainty-v1.md)

The RBF and Matérn 3/2 kernels represent different smoothness assumptions. The likelihood and leave-one-out procedures use measured spectra. The joint negative log predictive density (NLPD) is a proper probabilistic score in nats per pair. It penalizes both misplaced and excessively broad regions. [Rasmussen and Williams on kernels](https://gaussianprocess.org/gpml/chapters/RW4.pdf) · [Rasmussen and Williams on model selection](https://gaussianprocess.org/gpml/chapters/RW5.pdf) · [Bonilla et al. on separable covariance](https://papers.neurips.cc/paper_files/paper/2007/hash/66368270ffd51418ec58bd793f2d9b1b-Abstract.html) · [Gneiting and Raftery on predictive scores](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf)

## Results

Length-tuned Matérn 3/2 had the lowest mean held-out log loss on the archived P4 histories.

Means weight libraries equally. RMSE is per coordinate on the normalized PCA scale. Ellipse area is in squared normalized score units. Lower RMSE and NLPD are better.

| Model | RMSE | NLPD | 50% coverage | 80% coverage | 90% coverage | 95% coverage | Mean 90% area |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed length RBF | 0.170 | 2.608 | 18.0% | 35.3% | 44.9% | 52.7% | 0.124 |
| Scale-calibrated RBF | 0.170 | -0.538 | 62.4% | 82.8% | 88.8% | 92.1% | 0.860 |
| Length-tuned RBF | 0.148 | 0.774 | 38.7% | 57.0% | 65.6% | 71.5% | 0.311 |
| Length-tuned Matérn 3/2 | 0.122 | -1.415 | 66.7% | 82.9% | 88.1% | 91.2% | 0.273 |

Positive gains favor the first named variant. The paired descriptive 95% t intervals are based on the eight library means.

| Comparison | NLPD gain [95% interval] | RMSE gain [95% interval] |
| --- | ---: | ---: |
| Scale-calibrated RBF over fixed RBF | +3.145 [+2.420, +3.871] | +0.000 [+0.000, +0.000] |
| Length-tuned RBF over fixed RBF | +1.834 [+1.085, +2.583] | +0.022 [+0.013, +0.031] |
| Length-tuned Matérn 3/2 over fixed RBF | +4.022 [+3.301, +4.743] | +0.048 [+0.040, +0.057] |
| Length-tuned Matérn 3/2 over length-tuned RBF | +2.188 [+1.511, +2.866] | +0.026 [+0.014, +0.038] |

### Results by observation count

| Observations | Model | RMSE | NLPD | 90% coverage |
| ---: | --- | ---: | ---: | ---: |
| 10 | Fixed length RBF | 0.156 | 3.476 | 42.2% |
| 10 | Scale-calibrated RBF | 0.156 | -0.578 | 87.1% |
| 10 | Length-tuned RBF | 0.141 | 2.477 | 49.9% |
| 10 | Length-tuned Matérn 3/2 | 0.130 | -1.217 | 82.8% |
| 20 | Fixed length RBF | 0.185 | 1.739 | 47.7% |
| 20 | Scale-calibrated RBF | 0.185 | -0.497 | 90.6% |
| 20 | Length-tuned RBF | 0.155 | -0.930 | 81.4% |
| 20 | Length-tuned Matérn 3/2 | 0.114 | -1.613 | 93.3% |

## Fit diagnostics and interpretation

The median leave-one-out covariance multiplier was 5.64 with an interquartile range of 4.77 to 7.96. This arm changes the uncertainty scale while preserving the predicted structure.

Rescaling alone brought pooled nominal 90% coverage close to 90%, with unchanged RMSE and much larger prediction regions. Length tuning improved RBF point predictions relative to the fixed setting, with substantial undercoverage remaining. The tuned Matérn model achieved the lowest mean RMSE and log loss at both checkpoints. Its pooled 90% coverage was similar to the scale-only arm with smaller regions. Its 90% coverage varied from 82.8% at 10 observations to 93.3% at 20, and its nominal 50% regions overcovered in the pooled comparison.

- Length-tuned RBF selected a median length scale of 0.446 with an interquartile range of 0.397 to 0.500. The lower and upper grid boundaries were selected 0 and 0 times.
- Length-tuned Matérn 3/2 selected a median length scale of 0.889 with an interquartile range of 0.706 to 0.998. The lower and upper grid boundaries were selected 0 and 0 times.

These results concern held-out structure predictions in eight opened Synthetic D libraries. A separate acquisition replay would be needed to learn whether a better structure forecast changes one-step regret. MLflow contains per-prefix metrics and the agent review.
