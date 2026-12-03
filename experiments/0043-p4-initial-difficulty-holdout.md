# P4 experiment #43 · Initial held-out difficulty check

The 5.17 pp regret gap exceeded the 4 pp limit. Headroom and the exact-hit-rate gap passed. The XRD comparison stayed closed.

[Experiment issue](https://github.com/jonmui28/P4/issues/43)

## Question

Does the calibrated width match x2-only difficulty on fresh libraries?

## Design

Freeze width 0.06 and apply the same baseline rule once on 12 fresh libraries. Only a pass opens the XRD comparison on this panel.

P4 local Synthetic D continuation, ledger slot 2 of 10. The result contains 12 libraries and 144 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 12.26 | 7.32 | 34/72 |
| unlinked | Composition only | 17.43 | 9.43 | 36/72 |

The gate **failed**. Adaptive regret differed by 5.17 pp and exact-hit rate by 2.78 pp. The limits were 4 and 15 pp, respectively. Each objective also required at least 5 pp terminal regret and fewer than 80% exact hits.

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 02-heldout_baselines.json with SHA-256 d1905a37d2aeab776838c325337445cb17209afcba56156b30e81cd08b58ecc7
- Frozen protocol SHA-256 d318a05d1bd6874673c653c3c8ab00634a70cf6c94800c94fb7186b14de44de3
- Reviewed design SHA-256 f3582051b218d1fc5f2beb34eb57ac359b4cd4aafe2194d4fb0e32f609444e4e
- Execution source SHA-256 6cfaab2b57c41d5a239a86814cff60f0ebe7f0425ffc4de5254cec0661e37a4b
- The local result preserves library seeds, matched candidate histories, and policy metrics.
