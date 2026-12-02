# P4 experiment #40 · Integrated EI and XRD pairing on NbVMnO

The primary pairing-by-integration regret effect at 20 observations was **-0.41 [-7.48, +6.79] percentage points**, with a descriptive paired bootstrap interval. The integrated policy's simple effects with intact and shuffled spectra are reported below.

Locust Slurm job `179641` started its first block at 2026-12-02T17:37:57Z (UTC). It completed 120 trajectories from 24 matched starts, with 2,400 retrospective slots and zero new physical measurements.

[Experiment issue](https://github.com/jonmui28/P4/issues/40) · [MLflow summary](http://127.0.0.1:5002/#/experiments/5/runs/16a5a73460ad41c0b910ca1a966931e9) · [Timestamped source archive](0040-20261202T173757Z-p4-nbvmno-pima-ie-v1-code.zip)

## Researcher guidance and agent roles

The researcher directed the investigation toward integrated expected improvement (EI) to test whether uncertainty in predicted structure helps optimization. The factory designer and reviewer specified the factorial comparison, matching, budget and primary outcome. The results analyst and next-step proposer evaluated the imported evidence after the run.

## Design

We replayed the measured 300-candidate archive used in #32. Each policy received the same ten observations within each start and chose ten more. The four PIMA arms crossed intact or within-history shuffled XRD with mean-only or integrated EI. The matched composition-only trajectories came from #32. PIMA refit on each policy's own data. Model settings, acquisition code and variance scales transferred from #39, with only the spectral input and reconstruction width changed to 2,082 channels.

[Protocol](../benchmarks/p4-nbvmno-pima-ie/protocol.md) · [P4 #32](https://github.com/jonmui28/P4/issues/32) · [P4 #39](https://github.com/jonmui28/P4/issues/39)

## Results

![NbVMnO best-so-far regret and pairing by integration contrast](figures/p4-nbvmno-pima-ie-v1.png)

| Policy | Mean regret at 20 (pp) | Archive optimum found |
| --- | ---: | ---: |
| Composition only | 24.04 | 1/24 |
| Intact XRD, mean-only EI | 23.47 | 4/24 |
| Intact XRD, integrated EI | 23.83 | 5/24 |
| Shuffled XRD, mean-only EI | 26.72 | 3/24 |
| Shuffled XRD, integrated EI | 26.68 | 5/24 |

| Contrast | Gain (pp) [paired 95% interval] |
| --- | ---: |
| Pairing × integration (primary) | -0.41 [-7.48, +6.79] |
| Integration gain with intact XRD | -0.36 [-5.47, +4.22] |
| Integration gain with shuffled XRD | +0.05 [-5.36, +4.61] |
| Intact integrated EI over composition only | +0.21 [-6.35, +6.56] |
| Intact mean-only EI over composition only | +0.57 [-5.18, +6.07] |
| Intact over shuffled under integrated EI | +2.85 [-1.60, +8.27] |

Regret is the gap from the best measured property to the archive optimum divided by the archive property range and multiplied by 100. Lower regret is better. The primary interaction subtracts the shuffled integration gain from the intact integration gain. A positive interaction can result from an intact gain, a shuffled loss, or both. Bootstrap intervals resample whole starts and are conditional on this measured library and reused start scheme.

All 480 measured-only derangements and 48 zero-width checks verified. Quadrature orders disagreed on 20 integrated choices. Of those, 1 exceeded the predefined score-gap tolerance. The summary includes all 24 paired endpoints and diagnostics.

## Agent interpretation and next step

All 24 starts have matched observation-20 endpoints. The mean pairing-by-integration interaction was −0.41 regret points (95% paired interval −7.48 to +6.79), so its direction remains unresolved. Start 9 provides a specific sensitivity test. Its interaction was −25.21 points, and it contained the only quadrature disagreement above the prespecified threshold. The missing result is how that choice affected final regret. The measured archive permits a matched replay with zero new physical measurements.

Reconstruct the intact integrated-EI history for start 9 immediately before the logged disagreement at observation 18. Verify that the frozen policy's order-61 quadrature selects candidate 232 and the order-41 check selects candidate 49. Fork that history at this decision, select one candidate per branch, and resume the frozen policy through observation 20. Use the original seed schedule, covariance multipliers and tie rule, revealing archived bandgap and XRD only after each selection. Verify that the 232 branch reproduces the recorded endpoint. Report both endpoint regrets, then substitute the 49 branch for that single endpoint in a sensitivity analysis and recompute the mean interaction and its paired bootstrap interval using the original protocol.

The order labels above follow the logged implementation. The archived role output mislabeled the alternate check.

The final role outputs and evidence are available under `factory_follow_up` in MLflow.
