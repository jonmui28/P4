# P4 experiment #49 · Local versus global XRD shuffling

The local shuffle moved spectra about 0.305 simplex units on average versus 0.676 for the global shuffle. Intact XRD beat the closer shuffle by 5.95 pp. This control alone cannot establish a composition-independent causal effect.

[Experiment issue](https://github.com/jonmui28/P4/issues/49)

## Question

Does intact XRD help against a shuffle among nearby measured compositions?

## Design

On 16 linked libraries, add a measured-only derangement that minimizes total squared composition distance. Compare with an unrestricted derangement, intact XRD and x2-only. Preserve composition–property pairings and refit each policy on its own history.

P4 local Synthetic D continuation, ledger slot 8 of 10. The result contains 16 libraries and 384 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 17.42 | 12.50 | 28/96 |
| linked | Intact XRD | 13.12 | 7.13 | 61/96 |
| linked | Global shuffle | 22.27 | 17.54 | 23/96 |
| linked | Local shuffle | 19.07 | 11.45 | 37/96 |

| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| intact over x2 | +4.30 | [+2.21, +6.40] | 97.50% |
| intact over global shuffle | +9.14 | [+5.53, +13.05] | 97.50% |
| intact over local shuffle | +5.95 | [+4.08, +7.84] | 95.00% |
| local over global shuffle | +3.19 | [+1.06, +5.55] | 95.00% |

A positive gain favors the proposed improvement. These intervals use paired whole-library resampling and describe the tested synthetic panels.

| Shuffle | Mean displacement | Largest displacement |
| --- | ---: | ---: |
| Global shuffle | 0.676 | 1.414 |
| Local shuffle | 0.305 | 0.707 |

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 08-local_shuffle.json with SHA-256 c26d1f70bd00f8ff735762d3a460818ed5a254cb672d064b71f288133099fead
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
