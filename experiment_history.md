# P4 experiment history

| Campaign | Outcome | Records |
| --- | --- | --- |
| Three-arm discovery | Paired XRD had higher mean adaptive regret than composition-only on all six seeds. Holdback remains reserved. | [Summary](experiments/p4-three-arm-discovery-v1.md) · [GitHub issue](https://github.com/jonmui28/P4/issues/1) |
| Latent-band development calibration | Baseline headroom passed. Band predictability and paired-oracle utility fell short. | [Summary](experiments/p4-latent-band-calibration-v1.md) · [GitHub issue](https://github.com/jonmui28/P4/issues/2) |
| Latent-band matched-state replay | Paired XRD changed 10 of 112 next choices. Its mean one-step gain advantage over composition-only came from one seed. | [Summary](experiments/p4-latent-band-matched-replay-v1.md) · [GitHub issue](https://github.com/jonmui28/P4/issues/3) |
| Synthetic D stage 1 ablation | PCA and NMF both lowered regret relative to composition-only. Their average difference was small and sensitive to starting design. | [Summary](experiments/p4-synthetic-d-ablation-v1.md) · [GitHub issue #4](https://github.com/jonmui28/P4/issues/4) |
| Synthetic D transfer development | Both XRD policies improved three of four libraries. The agents selected a retrospective phase-map-by-property interaction test. | [Summary](experiments/p4-synthetic-d-transfer-development-v2.md) · [GitHub issue #5](https://github.com/jonmui28/P4/issues/5) |
| Synthetic D development interaction replay | The interaction estimates were positive. Both intervals included zero. The agents selected the planned frozen holdback comparison. | [Summary](experiments/p4-synthetic-d-transfer-interaction-v1.md) · [GitHub issue #6](https://github.com/jonmui28/P4/issues/6) |
| Synthetic D frozen holdback | Both unchanged XRD policies passed the point-estimate confirmation rule on the held-out family. | [Summary](experiments/p4-synthetic-d-transfer-holdback-v2.md) · [GitHub issue #7](https://github.com/jonmui28/P4/issues/7) |
| Synthetic D expected-improvement component replay | Replacing only the GP mean helped on early development histories. The agents selected a deployable mean-coordinate interpolation test. | [Summary](experiments/p4-transfer-ei-component-replay-v1.md) · [GitHub issue #8](https://github.com/jonmui28/P4/issues/8) |
| Synthetic D observed-only interpolation replay | The interpolation policy missed both advancement criteria. The agents selected a whole-profile permutation control. | [Summary](experiments/p4-transfer-interpolated-mean-replay-v1.md) · [GitHub issue #9](https://github.com/jonmui28/P4/issues/9) |
| Synthetic D measured-XRD pairing replay | Intact XRD pairing outperformed shuffling for PCA and NMF in both diagnostic cohorts. | [Summary](experiments/p4-measured-xrd-pairing-replay-v1.md) · [GitHub issue #10](https://github.com/jonmui28/P4/issues/10) |
| Synthetic D sequential XRD pairing | Intact XRD beat shuffled XRD. Its +2.51-point gain over composition remained uncertain at the two-point practical threshold. | [Summary](experiments/p4-synthetic-d-sequential-pairing-v1.md) · [GitHub issue #11](https://github.com/jonmui28/P4/issues/11) |
| PIMA shared-latent replay | The PIMA-inspired encoder missed both progression criteria and trailed PCA plus ridge by 16.73 percentage points. | [Summary](experiments/p4-pima-shared-latent-replay-v1.md) · [GitHub issue #12](https://github.com/jonmui28/P4/issues/12) |
| PIMA property-head diagnostic | The trained property head made next-choice regret worse for both encoders after all 960 archived GP choices were reproduced. | [Summary](experiments/p4-pima-property-head-replay-v1.md) · [GitHub issue #13](https://github.com/jonmui28/P4/issues/13) |

The experiment issues and reports link to the corresponding MLflow records.
