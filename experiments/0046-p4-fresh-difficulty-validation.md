# P4 experiment #46 · Fresh validation of width 0.0525

The 7.30 pp regret gap exceeded the 4 pp limit. The matched XRD branch stayed closed. The next slot used the predefined linked-only comparison.

[Experiment issue](https://github.com/jonmui28/P4/issues/46)

## Question

Does the width selected by fold-based calibration transfer to a held-out panel?

## Design

Evaluate the frozen width with x2-only on 24 fresh libraries. Only the original pooled difficulty gate can open the linked-versus-unlinked XRD comparison.

P4 local Synthetic D continuation, ledger slot 5 of 10. The result contains 24 libraries and 288 sequential trajectories, with six starts per library and 20 observations per trajectory. Physical acquisitions: zero.

Synthetic D uses 177 ternary compositions and 281-channel spectra. The x2-only policy uses a Matérn 5/2 property GP and expected improvement. The XRD policies use two principal components with a ridge forecast. Shared starts use the same ten ordered candidates. Operational policies use acquired data only. Adaptive regret averages normalized best-so-far regret over observations 11–20. Paired estimates average starts within each library and weight libraries equally.

## Results

| Objective or width | Policy | Adaptive regret (pp) | At observation 20 (pp) | Exact hits |
| --- | --- | ---: | ---: | ---: |
| linked | Composition only | 14.43 | 9.43 | 66/144 |
| unlinked | Composition only | 21.73 | 14.62 | 60/144 |

The gate **failed**. Adaptive regret differed by 7.30 pp and exact-hit rate by 4.17 pp. The limits were 4 and 15 pp, respectively. Each objective also required at least 5 pp terminal regret and fewer than 80% exact hits.

## Scope and provenance

The results apply to this Synthetic D generator, where phase is determined by composition.

- Local result record 05-fresh_validation.json with SHA-256 db3f60543dc4f128a04017e2da64acb78be50ffce2c4fc8a22979285d16a7160
- Frozen protocol SHA-256 7524778adac5e23dfd713b4b9894cba2ab135c946e69b80b2fb2cce1d8f8a7af
- Reviewed design SHA-256 7cf9c5dc267a188a4b8793469dc9292cbc20ac95200e16bb865954159395e1b6
- Execution source SHA-256 67c770ab76a5650df319b8a4587534705b6de523db042e476f23a6f05b10c04a
- The local result preserves library seeds, matched candidate histories, and policy metrics.
