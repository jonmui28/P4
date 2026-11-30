# P4 latent-band development calibration

Run `p4-latent-band-calibration-v1` added a narrow structural uplift to a property landscape with three broad composition peaks. It compared composition-only BO with paired and randomized true-spectrum oracles on eight development seeds. The study used 480 simulated acquisition slots, 480 property readings, and 416 spectra. True candidate spectra were evaluator-only.

| Frozen gate | Outcome |
| --- | --- |
| Baseline headroom | Passed. Median normalized trajectory regret was 0.32373 and final regret was at least 0.05 on six of eight seeds. |
| Band predictability | Fell short. Two of eight seeds met both prediction thresholds using spectra from the first twelve composition-only points. |
| True-XRD oracle utility | Fell short. Mean normalized regret was 0.31872 for paired spectra, 0.31883 for composition-only, and 0.31103 for randomized spectra. |

The benchmark did not qualify for learned-XRD evaluation under the prespecified criteria. The reviewed next step is a matched-history replay to check whether the true spectra change the next choice and whether those changes improve the best property. It requires zero new acquisitions and separate approval.

[Charter](../benchmarks/latent-band/campaigns/p4-latent-band-calibration-v1.json) · [Experiment issue](https://github.com/jonmui28/P4/issues/2) · [MLflow scoring run](http://127.0.0.1:5002/#/experiments/5/runs/2a266eb3204f45b8ae46bf4b19642697)
