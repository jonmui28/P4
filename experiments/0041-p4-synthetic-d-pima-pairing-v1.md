# P4 experiment #41 · Synthetic D counterpart to NbVMnO XRD pairing

This experiment added the shuffled mean-only and shuffled integrated PIMA policies to the existing Synthetic D comparison. The primary observation-20 pairing-by-integration estimate was **-0.06 [-6.31, +6.19] pp** on Synthetic D and **-0.41 [-7.48, +6.79] pp** on the measured NbVMnO archive.

Locust Slurm job `179734` started its first block at 2026-12-02T18:27:34Z UTC. It computed 128 shuffled trajectories with 1,280 adaptive choices and zero new physical measurements. The full analysis includes 320 paths and 6,400 observation slots across 64 matched starts. The factory designer and reviewer verified the scope specified by the researcher.

[Experiment issue](https://github.com/jonmui28/P4/issues/41) · [MLflow](http://127.0.0.1:5002/#/experiments/5/runs/3822faa8f8e94a1d857da07b410355d7) · [Timestamped code archive](0041-20261202T182734Z-p4-synthetic-d-pima-pairing-v1-code.zip)

## Design

Each Synthetic D arm started with the same ten observations within each start and made ten adaptive selections. The intact PIMA trajectories are from #39 and the composition-only controls are matching archived paths from #26. The two new arms used identical #39 PIMA and acquisition settings, with #40's derangement of observed whole spectra at every refit. Composition–property pairs stayed intact. Each policy saw only composition at candidate scoring time.

[Protocol](../benchmarks/p4-synthetic-d-pima-pairing/protocol.md) · [Synthetic D #39](0039-p4-pima-sequential-ei-v1.md) · [Composition-only archive #26](0026-p4-synthetic-d-sequential-tuned-structure-v2.md) · [NbVMnO #40](0040-p4-nbvmno-pima-ie-v1.md)

## Direct comparison at 20 observations

![Matched five-policy regret curves on both datasets](figures/0041-p4-synthetic-d-pima-pairing-v1.png)

| Policy | Synthetic D regret (pp) | NbVMnO regret (pp) |
| --- | ---: | ---: |
| Composition only | 14.69 | 24.04 |
| Intact XRD, mean-only EI | 13.85 | 23.47 |
| Intact XRD, integrated EI | 9.83 | 23.83 |
| Shuffled XRD, mean-only EI | 19.75 | 26.72 |
| Shuffled XRD, integrated EI | 15.68 | 26.68 |

| Contrast | Synthetic D gain (pp) [95% interval] | NbVMnO gain (pp) [95% interval] |
| --- | ---: | ---: |
| Pairing × integration (primary) | -0.06 [-6.31, +6.19] | -0.41 [-7.48, +6.79] |
| Integration gain with intact XRD | +4.01 [-0.22, +8.25] | -0.36 [-5.47, +4.22] |
| Integration gain with shuffled XRD | +4.07 [-0.50, +8.64] | +0.05 [-5.36, +4.61] |
| Intact integrated over composition only | +4.85 [-1.41, +11.12] | +0.21 [-6.35, +6.56] |

Regret measures the gap to the best candidate as a percentage of that library's property range. A positive integration gain means lower regret under integrated EI. The primary interaction is the intact integration gain minus the shuffled gain. The Synthetic D interval uses the eight library means. The NbVMnO interval resamples matched starts on one measured archive. The side-by-side comparison describes the tested cohorts and has no pooled cross-dataset significance test.

| Synthetic D library | Intact integration gain (pp) | Shuffled integration gain (pp) | Interaction (pp) |
| --- | ---: | ---: | ---: |
| tuned-d-01 | +9.39 | -4.55 | +13.94 |
| tuned-d-02 | -3.36 | +1.71 | -5.07 |
| tuned-d-03 | +4.05 | +7.48 | -3.43 |
| tuned-d-04 | -2.00 | +1.17 | -3.17 |
| tuned-d-05 | +6.65 | -0.50 | +7.15 |
| tuned-d-06 | +3.92 | +11.96 | -8.04 |
| tuned-d-07 | +2.35 | +7.27 | -4.92 |
| tuned-d-08 | +11.10 | +8.02 | +3.08 |

All 1,280 shuffled refits and 64 zero-width EI checks verified. Integration changed 273/640 choices on its own shuffled history. The final quadrature orders disagreed on 24 choices and 1 exceeded the predefined score-gap tolerance.

The logged material disagreements were tuned-d-01, start index 0, measurement 19 (primary order 61 chose 27, check order 41 chose 55).

## Factory interpretation and next step

All eight planned Synthetic D libraries reached observation 20. The remaining budget is zero, and the protocol authorizes no follow-up. Integration reduced mean endpoint regret by 4.01 percentage points of the library property range with intact XRD and by 4.07 points with shuffled XRD. The estimated extra benefit from correct pairing was −0.06 points, with a descriptive 95% interval of [−6.31, 6.19] across libraries. This leaves room for a benefit or loss of several points. On the single measured NbVMnO library, the integration gains were −0.36 points with intact XRD and +0.05 with shuffled XRD. Its estimated pairing benefit was also near zero at −0.41 points, with a 95% interval of [−7.48, 6.79] across matched starts. The difference in simple gains between cohorts is descriptive because the intervals summarize different sources of variation. The snapshot omits start-level integrity results, and one quadrature disagreement exceeded the numerical threshold. Its effect on endpoint regret is unknown.



The role traces and evidence are in `factory_follow_up` in MLflow.
