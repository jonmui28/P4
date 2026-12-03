# P4 experiment #50 · Sequential XRD feature scaling

Halving the scale reduced the intact-over-shuffled advantage by 3.18 pp. The shuffled policy improved more than the intact policy changed.

[Experiment issue](https://github.com/jonmui28/P4/issues/50)

## Question

How does halving the XRD feature coordinates affect the gain from correct pairing?

## Design

On 16 fresh linked libraries, compare x2-only and four XRD policies with intact and shuffled spectra at multipliers 1 and 0.5. Apply the multiplier to training and scoring coordinates in the property GP. Keep the spectral forecast procedure fixed.

P4 local Synthetic D continuation, ledger slot 9 of 10. The result contains 16 libraries and 480 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 16.06 | 11.40 | 41/96 |
| linked | Intact XRD | 12.86 | 7.56 | 53/96 |
| linked | Global shuffle | 20.08 | 13.50 | 36/96 |
| linked | Intact XRD at half scale | 13.37 | 8.58 | 49/96 |
| linked | Global shuffle at half scale | 17.41 | 12.04 | 38/96 |

| Paired contrast | Gain (pp) | Interval (pp) | Level |
| --- | ---: | ---: | ---: |
| intact over x2 | +3.20 | [+1.90, +4.39] | 97.50% |
| intact over global shuffle | +7.23 | [+4.86, +9.54] | 97.50% |
| pairing half minus original | -3.18 | [-5.26, -1.26] | 95.00% |
| half intact over x2 | +2.69 | [+1.56, +3.80] | 95.00% |
| half intact over half shuffle | +4.04 | [+2.63, +5.42] | 95.00% |

A positive gain favors the proposed improvement. These intervals use paired whole-library resampling and describe the tested synthetic panels.

| Shuffle | Mean displacement | Largest displacement |
| --- | ---: | ---: |
| Global shuffle | 0.676 | 1.414 |
| Global shuffle at half scale | 0.673 | 1.414 |

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 09-feature_scale.json with SHA-256 5536e40b6b6f7bf98e06e20529ef066efceaa9e8ccbbc9927826425114e00caa
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
