# P4 experiment #42 · Initial difficulty calibration

Width 0.06 was the only candidate to pass. Its regret gap was 0.91 pp and its exact-hit-rate gap was 2.78 pp. Freeze that width for independent validation.

[Experiment issue](https://github.com/jonmui28/P4/issues/42)

## Question

Can an unlinked composition-only landscape match the phase-linked objective under x2-only?

## Design

On six calibration libraries, compare the linked objective against six fixed Gaussian peak widths using x2-only. Select the qualifying width by the sum of the two normalized baseline gaps.

P4 local Synthetic D continuation, ledger slot 1 of 10. The result contains 6 libraries and 252 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 21.64 | 14.58 | 15/36 |
| 0.035 | Composition only | 46.43 | 41.42 | 5/36 |
| 0.06 | Composition only | 22.55 | 14.07 | 16/36 |
| 0.09 | Composition only | 11.07 | 3.11 | 29/36 |
| 0.13 | Composition only | 4.27 | 0.00 | 36/36 |
| 0.19 | Composition only | 1.58 | 0.00 | 36/36 |
| 0.26 | Composition only | 0.52 | 0.00 | 36/36 |

| Width | Pooled regret gap (pp) | Hit-rate gap (pp) | Gate |
| --- | ---: | ---: | --- |
| 0.035 | 24.79 | 27.78 | Fail |
| 0.06 | 0.91 | 2.78 | Pass |
| 0.09 | 10.57 | 38.89 | Fail |
| 0.13 | 17.37 | 58.33 | Fail |
| 0.19 | 20.06 | 58.33 | Fail |
| 0.26 | 21.11 | 58.33 | Fail |

Selected width was **0.06**.

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 01-calibration.json with SHA-256 2ed80f2a7bd9a258511dd130fd1945e77529a55702a5aee3ea9ed102004c744e
- Frozen protocol SHA-256 d318a05d1bd6874673c653c3c8ab00634a70cf6c94800c94fb7186b14de44de3
- Reviewed design SHA-256 f3582051b218d1fc5f2beb34eb57ac359b4cd4aafe2194d4fb0e32f609444e4e
- Execution source SHA-256 6cfaab2b57c41d5a239a86814cff60f0ebe7f0425ffc4de5254cec0661e37a4b
- The local result preserves library seeds, matched candidate histories, and policy metrics.
