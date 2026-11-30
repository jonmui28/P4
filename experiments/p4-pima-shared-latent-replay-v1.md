# PIMA shared-latent replay

The PIMA-inspired encoder missed both progression criteria and trailed PCA plus ridge by 16.73 percentage points.

- [Experiment issue #12](https://github.com/jonmui28/P4/issues/12) · [MLflow metrics and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/5cfc18b656654af5924206dd19058cc9) · [Frozen source](https://github.com/jonmui28/P4/tree/b4ec9d791850b5bb8f08e29598392b368604edd9/benchmarks/pima-shared-latent)
- Locust job `176720`

## Experimental design

[Charter](../benchmarks/pima-shared-latent/campaigns/p4-pima-shared-latent-replay-v1.json) · [Protocol](../benchmarks/pima-shared-latent/protocol.md) · [Worker](../benchmarks/pima-shared-latent/measurement.py) · [Scorer](../benchmarks/pima-shared-latent/score.py)

## Results

Scored **1,920** recommendations on archived observations, with zero new acquisitions and zero physical measurements.

Positive differences favor the candidate model named in the contrast. Pointwise intervals describe variation across library means.

| Contrast | Mean gain (pp) | 95% interval (pp) | Positive libraries |
| --- | ---: | ---: | ---: |
| masked latent | -1.68 | -5.98 to +2.62 | 5/8 |
| pca | -16.73 | -20.59 to -12.87 | 0/8 |
| composition | -9.24 | -14.05 to -4.42 | 0/8 |

**Prespecified gate.** masked latent missed, pca missed.

## Agent interpretation

- The replay matched all four methods on 96 archived starting histories across eight libraries. Each method saw the same observations at checkpoints 10, 20, 30, 40, and 59 and used the same greedy selection and tie-breaking rule. The paired and masked encoders also shared initialization seeds for their common parameters. The 1,920 recommendations used zero new simulated acquisitions and zero physical measurements.
- The paired encoder failed both advancement criteria. Against the masked encoder, it reduced normalized next-choice regret in five of eight libraries, but its equal-library mean gain was −1.68 percentage points (descriptive 95% interval −5.98 to +2.62). Against PCA plus ridge, it lost in all eight libraries, with a mean gain of −16.73 points (−20.59 to −12.87). Advancement required a mean gain of at least one point and wins in at least six libraries against each comparator. Sequential confirmation is unwarranted.
- Both learned encoders also trailed the archived composition predictor on average. The paired encoder's deficit was 9.24 points. Subtracting the two reported matched contrasts gives a 7.55-point deficit for the masked encoder. A performance loss shared by both methods therefore merits investigation before attributing the shortfall to XRD alignment.
- Choose one retrospective diagnostic for experiment 2. Test whether replacing the encoder's trained linear property head with the fixed RBF Gaussian process degraded candidate rankings. For each paired and masked encoder, freeze the fitted weights and score every eligible candidate twice, once with its own property head and once with the original Gaussian process. Reuse the same 96 histories, seeds, five checkpoints, candidate sets, tie rule, regret metric, and equal-library weighting. Check that the Gaussian process reproduces the archived choices before interpreting the head comparison. This uses the opened libraries as development data and requires zero new acquisitions.
- Prespecify that the Gaussian process explains a substantial share of the common deficit if switching to the trained head recovers at least half of each encoder's mean gap to the composition predictor (4.62 points for paired and 3.78 for masked), with lower regret in at least six of eight libraries for each encoder. A zero or negative mean recovery for both would count against that diagnosis. Intermediate or arm-specific recovery would leave it unresolved.

## Next decision

The paired encoder failed both advancement criteria. Its mean regret was 1.68 percentage points higher than the masked encoder’s despite wins in five of eight libraries, and 16.73 points higher than PCA plus ridge, with losses in all eight. Both encoders also trailed the composition predictor, by 9.24 points for paired and 7.55 for masked. The replay used a fixed RBF Gaussian process (GP) to select candidates from each learned representation, but it did not record choices from either encoder’s trained linear property head. Comparing the two predictors on identical frozen representations tests how much of the shared deficit the choice of predictor can explain. The failed pilot does not warrant sequential confirmation.

Run one retrospective predictor comparison on the same 96 histories at checkpoints 10, 20, 30, 40, and 59. Reproduce each paired and masked fit with its original prefix, preprocessing, and seed, then freeze its weights. Score every eligible candidate from composition alone using both the fitted linear property head and the original fixed GP on the same two-dimensional representation. Select the highest score with the original candidate-ID tie rule. Verify that the GP reproduces every archived choice before interpreting the comparison. Record choices before consulting eligible candidates’ property values. Compute recovery as GP regret minus head regret, with both regrets expressed as percentages of the full-library property range. Average matched differences over checkpoints and starts within each library, then weight the eight libraries equally. This replay requires zero new simulated acquisitions or physical measurements.

## Reproducibility

- Charter SHA-256 `1fce404d0005311cac9503f9ae4b616a719505b1f4129887446323a2295c4a8d`
- Score summary SHA-256 `cffbeb7acbcb0309d8a62f45a6534767b5b8edcdabe24872bd8c4bd327a50add`
