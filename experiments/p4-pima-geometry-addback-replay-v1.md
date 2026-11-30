# PIMA raw-composition geometry diagnostic

Adding raw composition distances improved the paired encoder by 3.95 points but missed the recovery criterion. The shared deficit remains unresolved.

- [Experiment issue #14](https://github.com/jonmui28/P4/issues/14) · [MLflow metrics and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/0ef6b8e353b142feb62f363e6de7e672) · [Frozen source](https://github.com/jonmui28/P4/tree/a4fe675a652caa5e3208523f1c8d36bb5bacbfc2/benchmarks/pima-geometry-addback)
- Locust job `176729`

## Experimental design

[Charter](../benchmarks/pima-geometry-addback/campaigns/p4-pima-geometry-addback-replay-v1.json) · [Protocol](../benchmarks/pima-geometry-addback/protocol.md) · [Worker](../benchmarks/pima-geometry-addback/measurement.py) · [Scorer](../benchmarks/pima-geometry-addback/score.py)

## Results

Scored **3,840** recommendations on archived observations, with zero new acquisitions and zero physical measurements.

Positive differences favor the candidate model named in the contrast. Pointwise intervals describe variation across library means.

| Contrast | Mean gain (pp) | 95% interval (pp) | Positive libraries |
| --- | ---: | ---: | ---: |
| paired raw geometry | +3.95 | -0.11 to +8.00 | 6/8 |
| paired scale only | -1.21 | -3.65 to +1.22 | 3/8 |
| paired raw vs original | -1.85 | -7.77 to +4.06 | 2/8 |
| masked raw geometry | +0.50 | -1.38 to +2.39 | 5/8 |
| masked scale only | +0.47 | -2.22 to +3.15 | 4/8 |
| masked raw vs original | -3.54 | -6.99 to -0.09 | 2/8 |

**Prespecified gate.** paired raw geometry missed, paired scale only missed, masked raw geometry missed, masked scale only missed.

## Agent interpretation

- Choose no next experiment. All three authorized experiments are complete. The latest replay found a partial benefit from restoring raw composition distances in the paired encoder, but neither encoder met the prespecified recovery criterion. The original recipe did not qualify for sequential testing.
- The comparisons used the same 96 archived histories across eight libraries, with identical observed prefixes of 10, 20, 30, 40 and 59 rows. The pilot matched initialization seeds for shared encoder parameters, and the diagnostics reused the frozen seeds and prefix preprocessing. Every experiment used zero new acquisitions and zero physical measurements. The latest replay reproduced all 1,440 archived choices, had zero collapsed fits and scored all 3,840 planned recommendations.
- At matched overall distance scale and with the same fixed RBF Gaussian process (GP), giving raw composition and learned distances equal weight reduced mean next-choice regret by 3.95 percentage points for the paired encoder (descriptive 95% interval −0.11 to 8.00). It improved 6 of 8 libraries, meeting the consistency requirement but falling short of the 4.62-point cutoff. The masked encoder gained 0.50 points (−1.38 to 2.39), improving 5 of 8 libraries against a 3.78-point cutoff and a requirement of 6 positive libraries.
- Changing the overall latent distance scale alone yielded mean regret reductions of −1.21 points for the paired encoder and +0.47 for the masked encoder, with improvements in 3 and 4 of 8 libraries, respectively. Using raw composition alone with the fixed RBF GP also yielded negative mean gains relative to the original latent inputs (−1.85 and −3.54 points, respectively).
- In the pilot, the paired encoder’s mean regret was 1.68 points higher than the masked encoder’s, 16.73 higher than PCA plus ridge, and 9.24 higher than the archived composition-only surrogate. It beat the masked encoder in 5 of 8 libraries and PCA plus ridge in none. In the second replay, switching from the fixed GP to each encoder’s own trained linear property head increased mean regret by 3.70 points for paired and 2.32 for masked.

## Next decision

All three authorized experiments are complete. The latest replay reproduced all 1,440 archived choices and scored all 3,840 planned recommendations. At matched distance scale, mixing raw composition and learned distances equally reduced mean next-choice regret by 3.95 percentage points for the paired encoder. It improved 6 of 8 libraries but fell short of its 4.62-point recovery threshold. The masked encoder gained 0.50 points against a 3.78-point threshold and improved 5 of 8 libraries. Both descriptive 95% intervals span zero. Scale matching alone also missed the recovery thresholds, and switching to the trained property heads increased mean regret for both encoders. The open question is whether the mixture restored composition distances that matter for ranking or happened to improve rankings in particular development libraries. The pilot failed its prespecified criterion for sequential testing.

## Reproducibility

- Charter SHA-256 `7320df8f2ff7d3cae56e2cda3dc52089f15447b75b9e977c38ac50a303018f54`
- Score summary SHA-256 `4908e0c87bce440fb3a49f9a6cecdeabc869e235ec081e0326f9c8a34f74bec0`
