# P4 experiment #45 · Difficulty calibration across two folds

Five widths qualified. The rule selected 0.0525, with a 1.37 pp pooled regret gap and equal pooled hit rates.

[Experiment issue](https://github.com/jonmui28/P4/issues/45)

## Question

Can a prespecified width match baseline difficulty across two fresh folds?

## Design

Use 24 libraries and seven frozen widths. Require the original pooled gates and separate 12-library fold limits of 6 pp for adaptive regret and 20 pp for exact hits, with headroom. Minimize the normalized pooled gap sum among qualifying widths.

P4 local Synthetic D continuation, ledger slot 4 of 10. The result contains 24 libraries and 1,152 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 15.90 | 10.15 | 60/144 |
| 0.0475 | Composition only | 19.87 | 12.62 | 58/144 |
| 0.0525 | Composition only | 17.28 | 10.39 | 60/144 |
| 0.0575 | Composition only | 15.02 | 8.27 | 65/144 |
| 0.0625 | Composition only | 13.66 | 7.75 | 68/144 |
| 0.0675 | Composition only | 12.48 | 6.90 | 67/144 |
| 0.0725 | Composition only | 10.94 | 5.30 | 77/144 |
| 0.0775 | Composition only | 9.35 | 3.97 | 86/144 |

| Width | Pooled regret gap (pp) | Hit-rate gap (pp) | Gate |
| --- | ---: | ---: | --- |
| 0.0475 | 3.97 | 1.39 | Pass |
| 0.0525 | 1.37 | 0.00 | Pass |
| 0.0575 | 0.88 | 3.47 | Pass |
| 0.0625 | 2.24 | 5.56 | Pass |
| 0.0675 | 3.42 | 4.86 | Pass |
| 0.0725 | 4.96 | 11.81 | Fail |
| 0.0775 | 6.55 | 18.06 | Fail |

Selected width was **0.0525**.

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 04-robust_calibration.json with SHA-256 54197a2bf475f62e51a14f13eb029f6c22b6998c4ffe1ab883cf584ebabceb48
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
