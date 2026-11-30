# PIMA property-head diagnostic

The trained property head made next-choice regret worse for both encoders after all 960 archived GP choices were reproduced.

- [Experiment issue #13](https://github.com/jonmui28/P4/issues/13) · [MLflow metrics and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/423fbc81543d4701b47e1dcbf721ec10) · [Frozen source](https://github.com/jonmui28/P4/tree/87edf15a3a614966815537a7d8af902214689e3c/benchmarks/pima-property-head)
- Locust job `176722`

## Experimental design

[Charter](../benchmarks/pima-property-head/campaigns/p4-pima-property-head-replay-v1.json) · [Protocol](../benchmarks/pima-property-head/protocol.md) · [Worker](../benchmarks/pima-property-head/measurement.py) · [Scorer](../benchmarks/pima-property-head/score.py)

## Results

Scored **1,920** recommendations on archived observations, with zero new acquisitions and zero physical measurements.

Positive differences favor the candidate model named in the contrast. Pointwise intervals describe variation across library means.

| Contrast | Mean gain (pp) | 95% interval (pp) | Positive libraries |
| --- | ---: | ---: | ---: |
| paired gp to head | -3.70 | -7.22 to -0.19 | 2/8 |
| masked gp to head | -2.32 | -4.65 to +0.02 | 1/8 |

**Prespecified gate.** paired gp to head missed, masked gp to head missed.

## Agent interpretation

- Replacing the fixed RBF Gaussian process (GP) with the encoder’s trained linear property head increased mean next-choice regret for both encoders. Measured as GP regret minus head regret, the paired encoder recovered −3.70 percentage points (95% interval −7.22 to −0.19), with improvement in 2 of 8 libraries. The masked encoder recovered −2.32 points (−4.65 to +0.02), with improvement in 1 of 8. Both missed their prespecified recovery cutoffs of +4.62 and +3.78 points and the minimum of 6 improving libraries. By the diagnostic’s decision rule, both nonpositive means count against the explanation that replacing the trained head caused a substantial share of the deficit.
- The head comparison used matched starting data, seeds and measurement budgets. Each GP and head scored the same eligible compositions from the same frozen encoder fit. The refits used the original seeds and preprocessing on 96 archived histories at 10, 20, 30, 40 and 59 observations. All arms used greedy selection and the same tie rule. Each experiment scored 1,920 offline recommendations with zero new synthetic acquisitions and zero physical measurements.
- The original recipe failed its advancement gate. The paired encoder’s mean gain was −1.68 points against the masked encoder, with 5 of 8 libraries improving, and −16.73 against PCA plus ridge, with 0 of 8 improving. Advancement required at least +1 point and 6 improving libraries against each comparator. Both learned encoders also trailed composition-only on average, by 9.24 points for paired and 7.55 for masked. That shared deficit motivates a diagnostic of the two-dimensional representation.
- Verified from the exact archived inputs and policy source that the centered raw ternary compositions have rank two and the composition predictor already receives two simplex coordinates. Retaining two PCs cannot test dimension truncation. Experiment 2's hard parity checks reproduced all 960 GP choices before the scorer could run.

## Next decision

Use the third and final experiment to test whether restoring raw composition distances improves next-choice rankings after controlling for the overall scale of the GP inputs. The paired and masked encoders trailed composition-only by 9.24 and 7.55 regret points. Switching from the fixed GP to the trained head increased mean regret by a further 3.70 and 2.32 points, respectively. All 960 archived GP choices were reproduced. These results count against the head-replacement explanation. The paired recipe also missed its advancement gate. The proposed PCA comparison cannot resolve the remaining question because the ternary inputs have centered rank two and retaining both unwhitened PCs preserves their distances.

Replay the same 96 archived histories at 10, 20, 30, 40 and 59 observations. Reproduce the archived composition-only and both latent GP choices before scoring any contrast. Freeze each original encoder fit. For each prefix, compute squared distances in the original GP input coordinates for raw composition and for the latent. Multiply all latent squared distances by one factor, the ratio of raw to latent mean pairwise squared distance among prefix observations. Record any zero latent mean as a collapsed fit and report it separately. Compare four views per encoder: original latent, scale-matched latent, raw composition alone (shared control), and a fixed 50:50 average of raw and scale-matched latent squared distances. The last two latent comparisons therefore have the same mean prefix distance, while the combined view restores candidate-specific raw geometry. Apply each metric consistently to training and prediction with the original fixed RBF GP, prefix targets, eligible IDs, greedy rule and tie handling. Fix the mixture weight before replay. Record choices before accessing eligible property truth. Score normalized regret in percentage points, average matched differences over starts and checkpoints within each library, then weight the eight libraries equally. Report library gains and descriptive 95% t intervals. This retrospective diagnostic uses zero new synthetic acquisitions and zero physical measurements.

## Reproducibility

- Charter SHA-256 `b1d3fc9d16562658930c6e1aef741ee7e1ae168438e22c8a4a8acc7bfc38e786`
- Score summary SHA-256 `2f23e1d41217280ee3103f62c1924efa94822882ac08a2b2e47cdfdc6c0ac3b3`
