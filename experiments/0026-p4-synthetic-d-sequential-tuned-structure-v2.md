# P4 sequential validation of tuned structure GP

Does predicting XRD with a likelihood-tuned Matérn model improve full adaptive optimization, and does using its uncertainty help?

- [Experiment issue #26](https://github.com/jonmui28/P4/issues/26) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/8411d35d44b84905a06fccac6ad06f21) · [Frozen source](https://github.com/jonmui28/P4/tree/19a5e0bc50f379ac834549089949631bac5a4ce6/benchmarks/synthetic-d-transfer/sequential-tuned-structure)
- Locust job 177336
- Started 2026-12-01T11:31:44Z (UTC)
- Last block finished 2026-12-01T11:38:00.365073+00:00 (UTC)
- [Timestamped code archive](0026-20261201T113144Z-p4-synthetic-d-sequential-tuned-structure-v2-code.zip)

## Design

Compare four policies on eight independently seeded fresh Synthetic D libraries. Each library has 12 ordered matched starts of ten observations. Each policy then makes 50 adaptive choices and refits using only its own measurements. All XRD-aware policies pass measured two-component PCA scores into the same property GP during training. They query unmeasured candidates using composition and predicted scores. The two tuned Matérn policies share the issue 25 profile-likelihood grid, including the noise-ratio floor, and differ in how they compute expected improvement (EI). Mean-only EI uses the expected score pair. Integrated EI averages conditional improvement over the joint structure distribution using the frozen quadrature.
[GP covariance and tuning](https://gaussianprocess.org/gpml/chapters/) · [Bonilla et al. on separable covariance](https://papers.neurips.cc/paper_files/paper/2007/hash/66368270ffd51418ec58bd793f2d9b1b-Abstract.html) · [Jones et al. on expected improvement](https://doi.org/10.1023/A%3A1008306431147) · [Girard et al. on prediction with uncertain inputs](https://papers.neurips.cc/paper_files/paper/2002/hash/f3ac63c91272f19ce97c7397825cc15f-Abstract.html)

Locust reproduced 16 archived baseline trajectories and 32 archived tuned-policy decisions before generating the fresh libraries. The first submission stopped on duplicate ordered starts before any fresh trajectories ran. It was replaced by the reviewed deterministic start-seed retry rule. The policy settings, library seed domain, and scoring rules were retained. The complete campaign ran 384 trajectories with 23,040 simulated slots, including 3,840 charged starts and 19,200 adaptive observations. It used zero physical measurements. [Protocol](../benchmarks/synthetic-d-transfer/sequential-tuned-structure/protocol.md) · [Charter](../benchmarks/synthetic-d-transfer/sequential-tuned-structure/campaigns/p4-synthetic-d-sequential-tuned-structure-v2.json) · [Tuned archive replay](0025-p4-pca-tuned-ridge-gp-v1.md)

## Results

PCA plus tuned Matérn 3/2 mean had the lowest mean trajectory regret.

Regret is the gap between the library optimum and the best observed property, scaled to percentage points of the full library property range. The primary outcome averages regret over evaluations 11 through 60. Lower is better.

| Policy | Mean trajectory regret | Regret at 20 | Regret at 40 | Regret at 60 |
| --- | ---: | ---: | ---: | ---: |
| Composition-only BO | 9.20 | 17.34 | 1.37 | 0.14 |
| PCA plus fixed RBF ridge | 5.03 | 4.47 | 0.00 | 0.00 |
| PCA plus tuned Matérn 3/2 mean | 4.27 | 2.92 | 0.00 | 0.00 |
| PCA plus tuned Matérn 3/2 integrated EI | 4.57 | 2.85 | 0.00 | 0.00 |

Gain is comparator regret minus test regret. The pointwise 95% t intervals use the eight independent library means. Two points over composition-only is the practical threshold. The other thresholds are zero.

| Comparison | Paired gain [95% interval] | Decision |
| --- | ---: | --- |
| Tuned mean over composition-only | +4.93 [+3.69, +6.18] | cleared |
| Tuned mean over fixed ridge | +0.76 [+0.38, +1.14] | cleared |
| Integrated EI over composition-only | +4.63 [+3.42, +5.83] | cleared |
| Integrated EI over fixed ridge | +0.46 [-0.03, +0.94] | inconclusive |
| Integrated EI over tuned mean | -0.31 [-0.80, +0.19] | inconclusive |
| Fixed ridge over composition-only | +4.17 [+2.77, +5.57] |  |

## Interpretation and next decision

The direct paired interval includes zero. The benefit of propagating structure uncertainty remains unresolved.

The tuned mean-only policy cleared both advancement thresholds. Its pointwise regret gain was 4.93 points over composition-only and 0.76 points over fixed ridge. The integrated policy cleared the practical threshold against composition alone. Its intervals crossed zero against fixed ridge and the tuned mean. Use the mean-only policy as the supported choice for this Synthetic D family.

All three structure-aware policies reached the library maximum by evaluation 40 on every start. At evaluation 20, optimum hits out of 96 were 50 for composition-only, 76 for fixed ridge, 81 for tuned mean and 80 for integrated EI. Their differences in average trajectory regret describe how quickly they found high-property candidates.

On the integrated policy's own histories, variance propagation changed 3,396 of 4,800 adaptive choices relative to selecting by the fitted mean. That count describes how often the decision rule changed the next choice. The trajectory contrast measures the resulting performance.

| Tuned arm | Noise floor | Noise ceiling | Length floor | Length ceiling |
| --- | ---: | ---: | ---: | ---: |
| PCA plus tuned Matérn 3/2 mean | 4,200 | 68 | 0 | 0 |
| PCA plus tuned Matérn 3/2 integrated EI | 4,111 | 70 | 0 | 0 |

The boundaries constrain the policy's fit. These frequencies leave the physical noise level unresolved. The study evaluates only the Synthetic D generator family. MLflow contains the exact fresh library manifest, generated fixture, trajectory records, paired metrics and agent review.
