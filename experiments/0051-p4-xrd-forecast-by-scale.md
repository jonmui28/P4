# P4 experiment #51 · Exact versus forecast XRD at two feature scales

Exact spectra reduced one-step regret by 1.26 pp at full scale and 0.55 pp at half scale. The interval for the scale interaction included zero.

[Experiment issue](https://github.com/jonmui28/P4/issues/51)

## Question

Does candidate XRD forecast error change the next choice differently at full and half feature scale?

## Design

On 16 disjoint linked libraries, use the same x2-only histories after observations 10 and 15. At each scale hold the fitted property GP, candidate set and EI rule fixed. Substitute exact spectra only in evaluator diagnostics.

P4 local Synthetic D continuation, ledger slot 10 of 10. The result contains 16 libraries and 96 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results


| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| exact over forecast intact | +1.26 | [+0.32, +2.26] | 95.00% |
| exact over forecast intact half | +0.55 | [-0.21, +1.62] | 95.00% |
| forecast loss half minus original | -0.70 | [-1.70, +0.24] | 95.00% |

A positive gain favors the proposed improvement. These intervals use paired whole-library resampling and describe the tested synthetic panels.

Compared 192 fixed histories.

### After 10 observations

| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| exact over forecast intact | +1.40 | [+0.11, +2.73] | 95.00% |
| exact over forecast intact half | +0.51 | [+0.04, +1.13] | 95.00% |
| forecast loss half minus original | -0.89 | [-2.27, +0.45] | 95.00% |

### After 15 observations

| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| exact over forecast intact | +1.11 | [-0.03, +2.62] | 95.00% |
| exact over forecast intact half | +0.59 | [-0.62, +2.21] | 95.00% |
| forecast loss half minus original | -0.52 | [-2.23, +0.94] | 95.00% |

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 10-forecast_by_scale.json with SHA-256 034c2134e29368b065771e79cf7d0ef2a2ddc51a0c689301d01e5c1f2e52279e
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
