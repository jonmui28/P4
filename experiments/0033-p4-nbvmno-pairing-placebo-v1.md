# P4 experiment #33 · Nb–V–Mn–O shuffle robustness and random-feature control

The shuffled-XRD advantage over intact XRD repeated under all four fresh seeds. Random features matched to the PCA variances also beat intact XRD. The direct random-versus-shuffle difference remained inconclusive.

- Locust Slurm job 178235. The first block started on 2026-12-01 at 23:16:37 UTC. The last block completed at 23:18:10 UTC.
- 48 matched starts, 384 scored trajectories, and 23,040 archived evaluation slots, including 3,840 initialization slots. Zero new physical or simulated measurements.
- [GitHub issue #33](https://github.com/jonmui28/P4/issues/33) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/ee00385ad46d45f3a0c0f05d8e7736cc) · [Timestamped code archive](0033-20261201T231637Z-p4-nbvmno-pairing-placebo-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/af791456b78eeb9b10c916ca683edf5be4093d1a/benchmarks/p4-nbvmno-pairing-placebo)

## Hypothesis and design

In #32, shuffled XRD reached the exact archived optimum faster than correctly paired XRD. This follow-up tests whether the advantage recurs under fresh shuffle seeds and whether random features with matched PCA variances can reproduce it.

Keep the same 48 ordered ten-point starts, maximum of 60 evaluations and original archived baselines. On each start, run a whole-spectrum shuffle and a random-feature control under four new prespecified seeds. Both arms choose 50 adaptive points from their own observed histories. The shuffle reassigns currently observed spectra to observed compositions. The random control centers and orthogonalizes two Gaussian columns, scales each to the corresponding observed PC standard deviation, and redraws the values at each update. It uses the PCA variances without retaining the mapping between any physical spectrum and its composition. Both arms use the same fixed RBF ridge feature prediction and Matérn 5/2 property GP with expected improvement.

The primary endpoint is the restricted mean time to the exact archived optimum. A miss counts as 60 evaluations. Hit fractions, mean trajectory regret, and terminal regret are secondary. To obtain each pooled 95% interval, average the four new seeds within each start and resample the 48 matched starts. Report the range of seed means separately. The original shuffle seed is a historical reference. The intervals are conditional on the four seeds and this measured library.

[Protocol](../benchmarks/p4-nbvmno-pairing-placebo/protocol.md) · [Executable charter](../benchmarks/p4-nbvmno-pairing-placebo/campaigns/p4-nbvmno-pairing-placebo-v1.json) · [Measured pairing replay #32](0032-p4-nbvmno-sequential-pairing-v1.md)

## Verification and results

The replay reproduced the original shuffle's 50 adaptive choices and assignments on the first #32 start. The scorer verified all 9,600 new derangements and regenerated all 9,600 random feature draws from their keys and observed scale pairs.

| Policy | Optimum hits by 60 | Mean evaluations to optimum, capped at 60 | Mean adaptive regret | Terminal regret |
| --- | ---: | ---: | ---: | ---: |
| Composition only, #32 | 17/48 | 52.85 | 18.15 | 8.89 |
| Intact XRD, #32 | 26/48 | 45.81 | 18.20 | 9.09 |
| Original shuffled XRD, #32 | 39/48 | 38.98 | 13.97 | 5.54 |
| Shuffled XRD, four fresh seeds | 159/192 | 37.02 | 12.31 | 5.20 |
| Random features, four fresh seeds | 161/192 | 34.42 | 11.56 | 5.02 |

The 192 trajectories for each randomized policy reuse 48 starts. The pooled analysis uses 48 start means. Positive gains favor the first named policy. The comparisons below show paired pointwise 95% bootstrap intervals. Regret is in percentage points of the full property range.

| Contrast | Evaluations saved | Mean adaptive regret improvement | Terminal regret improvement |
| --- | ---: | ---: | ---: |
| Shuffled over intact | +8.79 [+3.27, +14.16] | +5.90 [+1.74, +9.97] | +3.89 [−0.43, +8.31] |
| Random over intact | +11.39 [+6.14, +16.49] | +6.64 [+2.52, +10.70] | +4.07 [−0.02, +8.27] |
| Shuffled over composition only | +15.83 [+10.83, +20.68] | +5.84 [+3.12, +8.69] | +3.69 [−0.53, +7.98] |
| Random over composition only | +18.43 [+13.84, +22.79] | +6.59 [+3.75, +9.62] | +3.87 [−0.05, +7.85] |
| Random over shuffled | +2.60 [−0.21, +5.58] | +0.75 [−1.66, +3.30] | +0.18 [−2.19, +2.71] |

| Fresh seed | Shuffled hits | Random hits | Shuffled evaluations saved vs intact | Random evaluations saved vs intact |
| --- | ---: | ---: | ---: | ---: |
| 387129731 | 38/48 | 41/48 | +8.69 | +10.92 |
| 387129763 | 42/48 | 42/48 | +10.19 | +14.60 |
| 387129797 | 39/48 | 38/48 | +6.90 | +9.60 |
| 387129827 | 40/48 | 40/48 | +9.40 | +10.44 |

The seed-level time-to-target gains versus intact ranged from 6.90 to 10.19 evaluations for shuffled XRD and 9.60 to 14.60 for random features. The random-versus-shuffled mean gain ranged from 1.04 to 4.42 evaluations. The paired pooled interval spans zero for that comparison.

## Interpretation and next step

The random-feature control establishes that the advantage over intact XRD can arise without the physical composition–spectrum pairing on this closed pool. It retains the two marginal PCA variances estimated from observed spectra. The replay does not isolate whether the advantage comes from changing the GP’s feature geometry, from redrawing the features at each update, or from the way those changes interact with expected improvement. It also does not establish a general failure of CL-XRD-BO across materials.

The factory results analyst and next-step proposer recommend comparing two controls that use no XRD input. Both would begin with the same unit-variance random features. One would keep each specimen’s assigned values fixed and the other would redraw them at each update. Pair the redrawn features with the underlying draws from #33 to test what changes when the observed PCA variances are removed. This would distinguish the effect of redrawing from the effect of matching spectral variances under the same ridge, property GP and expected improvement policy. The advice is archived under `factory_follow_up` in MLflow. The follow-up remains a proposal.
