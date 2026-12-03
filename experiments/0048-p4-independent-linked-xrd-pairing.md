# P4 experiment #48 · Independent linked-only XRD comparison

Intact XRD reduced adaptive regret by 2.47 pp versus x2-only and 6.42 pp versus global shuffling. Both adjusted intervals excluded zero.

[Experiment issue](https://github.com/jonmui28/P4/issues/48)

## Question

Do the operational pairing results recur on a separate linked-only panel?

## Design

Run the same three policies and paired contrasts on 16 new linked libraries regardless of the first panel's result. Report this panel separately.

P4 local Synthetic D continuation, ledger slot 7 of 10. The result contains 16 libraries and 288 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 14.94 | 9.43 | 39/96 |
| linked | Intact XRD | 12.47 | 6.21 | 59/96 |
| linked | Global shuffle | 18.89 | 14.66 | 14/96 |

| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| intact over x2 | +2.47 | [+1.08, +3.88] | 97.50% |
| intact over global shuffle | +6.42 | [+3.53, +9.85] | 97.50% |

A positive gain favors the proposed improvement. These intervals use paired whole-library resampling and describe the tested synthetic panels.

| Shuffle | Mean displacement | Largest displacement |
| --- | ---: | ---: |
| Global shuffle | 0.662 | 1.414 |

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 07-independent_linked.json with SHA-256 aa9f372d5b2554b0071e0ecdb9f58ec6b515338d2316b733b2d0640ff6eb2507
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
