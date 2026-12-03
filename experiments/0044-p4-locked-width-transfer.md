# P4 experiment #44 · Independent check of width 0.06

The independent panel missed the regret and hit-rate gates. The unlinked objective was easier on this panel and harder on the earlier holdout. The pooled average masks that reversal.

[Experiment issue](https://github.com/jonmui28/P4/issues/44)

## Question

Does the original difficulty mismatch recur on an independent panel at the locked width?

## Design

Replay x2-only at the locked width on 16 fresh libraries. Summarize the two holdouts separately and pool the 28 library means descriptively. This panel cannot select a width or open XRD scoring.

P4 local Synthetic D continuation, ledger slot 3 of 10. The result contains 16 libraries and 192 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 20.12 | 14.01 | 36/96 |
| unlinked | Composition only | 14.13 | 6.25 | 61/96 |

The gate **failed**. Adaptive regret differed by 5.99 pp and exact-hit rate by 26.04 pp. The limits were 4 and 15 pp, respectively. Each objective also required at least 5 pp terminal regret and fewer than 80% exact hits.

The pooled unlinked minus linked gap across 28 libraries was -1.20 pp.

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 03-locked_width_transfer.json with SHA-256 7f7abc0932e6b6c4430f395404e12f07a5df75d20ff9188a6d5702fa5addfdeb
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
