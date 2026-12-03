# P4 experiment #47 · Sequential XRD pairing on the linked objective

Intact XRD beat the global shuffle by 6.33 pp. Its 1.92 pp gain over x2-only was uncertain at the adjusted 97.5% interval.

[Experiment issue](https://github.com/jonmui28/P4/issues/47)

## Question

Does intact XRD improve adaptive search over x2-only and globally shuffled measured XRD?

## Design

Use 16 fresh linked libraries. Compare x2-only, intact XRD, and whole-spectrum derangement of acquired rows after each refit. This branch was prespecified for a failed difficulty match.

P4 local Synthetic D continuation, ledger slot 6 of 10. The result contains 16 libraries and 288 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 16.01 | 9.58 | 37/96 |
| linked | Intact XRD | 14.09 | 7.97 | 41/96 |
| linked | Global shuffle | 20.42 | 14.89 | 15/96 |

| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| intact over x2 | +1.92 | [-0.24, +4.16] | 97.50% |
| intact over global shuffle | +6.33 | [+4.37, +8.25] | 97.50% |

A positive gain favors the proposed improvement. These intervals use paired whole-library resampling and describe the tested synthetic panels.

| Shuffle | Mean displacement | Largest displacement |
| --- | ---: | ---: |
| Global shuffle | 0.673 | 1.414 |

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 06-pairing.json with SHA-256 574611b38419a14544853aea96722ff2526c84cbb4b6b80c74d1b983c2b19187
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
