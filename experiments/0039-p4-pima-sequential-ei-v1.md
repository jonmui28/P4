# P4 experiment #39 · Sequential PIMA uncertainty comparison

The paired endpoint interval spans zero, leaving the direction of the campaign effect unresolved.

Locust Slurm job `179543` completed 128 trajectories in 64 matched pairs across eight Synthetic D libraries. The campaign charged 2,560 simulated slots, including 1,280 adaptive selections, and used zero new physical measurements. The first block started at 2026-12-02T16:55:04Z (UTC).

[Experiment issue](https://github.com/jonmui28/P4/issues/39) · [MLflow summary run](http://127.0.0.1:5002/#/experiments/5/runs/194ce264683a42fab49814a3359c7c66) · [Timestamped source archive](0039-20261202T165504Z-p4-pima-sequential-ei-v1-code.zip) · [Frozen source](https://github.com/jonmui28/P4/tree/0d982c1d86fdd10652263198e746283ca4634d6c/benchmarks/p4-pima-sequential-ei)

## Question and design

Does integrating the restored PIMA composition encoder's latent variance into expected improvement help maximize the property within 20 observations? Both arms started from the same ordered 10 measurements within each library and start, then chose 10 points adaptively. They used the same restored PIMA model and property GP and refit on their respective observed histories. Mean-only EI used the latent mean. Integrated EI averaged conditional EI over the frozen, rescaled latent forecast from #38, interpolating its two variance multipliers by observation count on the log scale. Only composition was available for each candidate before choice.

The factory designer proposed the matched comparison. The reviewer marked the design ready after confirming what the eight-block limit counted. This exploratory comparison reused the #26 libraries opened by #38. [Matched protocol](../benchmarks/p4-pima-sequential-ei/protocol.md) · [Calibration audit #38](https://github.com/jonmui28/P4/issues/38)

## Results

![Library-weighted best-so-far regret and matched gain](figures/p4-pima-sequential-ei-v1.png)

Regret is the gap between the known library maximum and the best property found, as a percentage of that library's full property range. Lower is better. Gain is mean-only regret minus integrated regret, so positive values favor integration. Intervals are descriptive paired 95% t intervals over eight equally weighted library means.

| Measurements per arm | Mean-only regret (pp) | Integrated regret (pp) | Integrated gain (pp) [95% interval] |
| ---: | ---: | ---: | ---: |
| 10 | 55.68 | 55.68 | +0.00 [+0.00, +0.00] |
| 11 | 50.02 | 49.58 | +0.44 [-3.36, +4.24] |
| 15 | 28.85 | 24.01 | +4.84 [-1.32, +11.00] |
| 20 | 13.85 | 9.83 | +4.01 [-0.22, +8.25] |

Integrated EI had positive endpoint gain on 6 of eight libraries. It changed the first acquisition in 43/64 pairs and selected a different candidate than the mean policy on the integrated policy's own history at 379/640 decisions. The two adaptive trajectories made different choices at 563/640 same-budget steps.

All eight historical property GP replay checks and all 64 zero-variance EI checks passed. The integration used the refined grid at 178 decisions. The final orders disagreed on 39 decisions and the higher-order EI difference exceeded the protocol's 0.002 threshold in 1 cases.

| Library | Mean-only regret at 20 (pp) | Integrated regret at 20 (pp) | Integrated gain (pp) |
| --- | ---: | ---: | ---: |
| tuned-d-01 | 23.34 | 13.94 | +9.39 |
| tuned-d-02 | 19.71 | 23.07 | -3.36 |
| tuned-d-03 | 13.00 | 8.95 | +4.05 |
| tuned-d-04 | 2.59 | 4.59 | -2.00 |
| tuned-d-05 | 15.56 | 8.91 | +6.65 |
| tuned-d-06 | 3.92 | 0.00 | +3.92 |
| tuned-d-07 | 2.35 | 0.00 | +2.35 |
| tuned-d-08 | 30.31 | 19.21 | +11.10 |

The result concerns the frozen restored PIMA policies on reused synthetic libraries. The campaign compares their optimization decisions. The calibration of the encoder distribution and the value of XRD relative to composition-only BO remain distinct questions.

## Factory analysis and next step

All 64 matched pairs reached the planned endpoint of 20 observations per arm, exhausting the measurement budget. Integrated expected improvement reduced mean endpoint regret by 4.01 percentage points of the library property range, from 13.85 to 9.83. Six of eight libraries favored integration, but the descriptive 95% interval for the average gain (−0.22 to +8.25 points) includes a small disadvantage. Integration changed 379 of 640 choices when both rules used the same history, so its effect on selection is clear. At measurement 18 of tuned-d-04, start 3, two quadrature orders selected different candidates. The endpoint effect of that decision is unknown because the alternate path was never observed. If transfer becomes decision-relevant, the smallest informative follow-up would be a separately funded paired replay on one previously unused Synthetic D library, with matched starts, frozen policies, a common seed schedule, and the 20-observation endpoint fixed in advance. That would test whether the gain recurs on that library. Estimating an average transfer effect would require additional independent libraries.

The evidence and role outputs are in the MLflow `factory_follow_up` artifact folder.
