# P4 tuned structure policy on experimental archives

Does the Synthetic D policy transfer to closed-pool optimization replays using experimentally measured responses and XRD?

- [Experiment issue #27](https://github.com/jonmui28/P4/issues/27) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/91b9cf0bc3414137b93fe083d3a5528e) · [Frozen source](https://github.com/jonmui28/P4/tree/042d004e10303215861a55811b4880cf16c64bef/benchmarks/experimental-structure-replay)
- Locust job 177351
- Started 2026-12-01T11:53:06Z (UTC)
- Last block finished 2026-12-01T11:54:37.714633+00:00 (UTC)
- [Timestamped code archive](0027-20261201T115306Z-p4-experimental-structure-replay-v1-code.zip) · [Scoring recovery archive](0027-20261201T115306Z-p4-experimental-structure-replay-v1-scoring-recovery-code.zip)

## Design

Replay the frozen composition-only, PCA plus fixed RBF ridge, and likelihood-tuned Matérn 3/2 mean-only policies from issue 26. Compare four objectives on three physical candidate libraries. The two FeCoNi properties share composition and XRD rows and all starting IDs. FeGaPd uses the measured scanning SQUID response before the CAMEO benchmark modification. The evaluator accepts all samples tied at the recorded maximum.
[FeCoNi benchmark](https://www.nist.gov/publications/benchmarking-active-learning-strategies-materials-optimization-and-discovery) · [FeGaPd CAMEO source](https://www.nature.com/articles/s41467-020-19597-w.pdf#page=8) · [Nb-V-Mn-O source](https://arxiv.org/abs/1610.02005)

Each policy gets the same 24 composition-based starts per objective. Each start has ten observed candidates. Policies then make 50 adaptive choices from their own revealed data. The XRD policies fit PCA on measured spectra and query using predicted score means. The optimizer receives neither the archived target nor unselected spectra or outcomes. The Locust job verified all four archive checksums and reproduced 24 issue-26 decisions before replay. The full run scored 288 trajectories and 17,280 archived slots with zero physical measurements.
Locust scoring job 177354 recovered all 24 sealed blocks after a NumPy-integer JSON serialization error in the original scorer. The recovery reused every choice and outcome from the original trajectory job.

[Protocol](../benchmarks/experimental-structure-replay/protocol.md) · [Charter](../benchmarks/experimental-structure-replay/campaigns/p4-experimental-structure-replay-v1.json) · [Frozen Synthetic D policy](0026-p4-synthetic-d-sequential-tuned-structure-v2.md)

## Time to the archived target

Fixed PCA plus ridge gave the clearest exact-target benefit on the Nb-V-Mn-O library.

The exact target is the best measured value in the prepared archive. All exact ties count. Hits during initialization count at evaluation 10. Restricted mean time charges 60 for a miss and keeps the hit fraction as a separate outcome. The near-best target is within 5% of the archived property range of the maximum. It is a benchmark tolerance.

| Archived objective | Candidates | XRD channels | Exact target | Eligible exact / near-best candidates | Exact hits at initialization |
| --- | ---: | ---: | ---: | ---: | ---: |
| FeCoNi Kerr rotation | 921 | 89 | 0.82504 mrad | 1 / 2 | 3/24 |
| FeCoNi coercivity | 921 | 89 | 10.934 mT | 1 / 2 | 0/24 |
| FeGaPd measured SQUID | 278 | 551 | 10 archived voltage | 19 / 23 | 5/24 |
| Nb-V-Mn-O band gap | 300 | 2082 | 2.42159 eV | 1 / 1 | 0/24 |

| Objective | Policy | Exact hits by 60 | Restricted time to exact | Near-best hits by 60 | Restricted time to near-best | Mean trajectory regret (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FeCoNi Kerr rotation | Composition-only | 24/24 | 12.25 | 24/24 | 12.25 | 0.25 |
| FeCoNi Kerr rotation | PCA plus fixed RBF ridge | 24/24 | 12.42 | 24/24 | 12.42 | 0.21 |
| FeCoNi Kerr rotation | PCA plus tuned Matérn mean | 24/24 | 12.67 | 24/24 | 12.62 | 0.28 |
| FeCoNi coercivity | Composition-only | 3/24 | 55.71 | 9/24 | 50.38 | 9.97 |
| FeCoNi coercivity | PCA plus fixed RBF ridge | 5/24 | 54.00 | 14/24 | 42.04 | 9.29 |
| FeCoNi coercivity | PCA plus tuned Matérn mean | 5/24 | 52.12 | 16/24 | 43.08 | 8.51 |
| FeGaPd measured SQUID | Composition-only | 24/24 | 12.29 | 24/24 | 12.12 | 0.18 |
| FeGaPd measured SQUID | PCA plus fixed RBF ridge | 24/24 | 12.79 | 24/24 | 12.17 | 0.25 |
| FeGaPd measured SQUID | PCA plus tuned Matérn mean | 24/24 | 13.00 | 24/24 | 11.79 | 0.30 |
| Nb-V-Mn-O band gap | Composition-only | 7/24 | 52.29 | 7/24 | 52.29 | 14.11 |
| Nb-V-Mn-O band gap | PCA plus fixed RBF ridge | 16/24 | 39.54 | 16/24 | 39.54 | 12.76 |
| Nb-V-Mn-O band gap | PCA plus tuned Matérn mean | 9/24 | 53.33 | 9/24 | 53.33 | 18.71 |

## Paired comparisons

Positive values are fewer charged evaluations for the tuned policy. The descriptive pointwise 95% intervals compare the same starts conditional on each archived library.

| Objective | Exact target gain versus composition | Exact target gain versus fixed ridge | Near-best gain versus composition | Near-best gain versus fixed ridge |
| --- | ---: | ---: | ---: | ---: |
| FeCoNi Kerr rotation | -0.42 [-1.26, +0.43] | -0.25 [-0.92, +0.42] | -0.38 [-1.20, +0.45] | -0.21 [-0.88, +0.46] |
| FeCoNi coercivity | +3.58 [-3.67, +10.83] | +1.88 [-4.73, +8.48] | +7.29 [-1.29, +15.87] | -1.04 [-9.08, +6.99] |
| FeGaPd measured SQUID | -0.71 [-1.76, +0.34] | -0.21 [-1.35, +0.93] | +0.33 [-0.25, +0.91] | +0.38 [-0.44, +1.19] |
| Nb-V-Mn-O band gap | -1.04 [-6.60, +4.52] | -13.79 [-22.17, -5.41] | -1.04 [-6.60, +4.52] | -13.79 [-22.17, -5.41] |

## Interpretation

The tuned Matérn policy did not establish faster exact attainment on any objective. All arms reached FeCoNi Kerr and FeGaPd’s measured plateau on every start. On FeCoNi coercivity, tuned Matérn had lower mean trajectory regret than composition-only, with exact attainment still inconclusive. On Nb-V-Mn-O, fixed ridge reached the recorded maximum in 16 of 24 starts, compared with 9 for tuned Matérn and 7 for composition-only. Fixed ridge saved 12.75 restricted evaluations relative to composition-only (paired 95% interval 3.82 to 21.68), and 13.79 relative to tuned Matérn (5.41 to 22.17). The Synthetic D advantage did not establish a default tuned policy for these measured libraries.

The comparisons concern the recorded candidate pools, assay values, and matched start generator. The two FeCoNi objectives do not supply independent physical libraries. FeGaPd's sensor saturation limits what exact attainment can say about ranking among tied samples. The complete paired metrics and decisions are in MLflow.
