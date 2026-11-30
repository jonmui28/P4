# P4 latent-band matched-state replay

The replay audited all 112 planned states from eight archived composition-only trajectories. It compared the same three frozen candidate-scoring rules at each state and locked each rule's next choice before scoring simulated property outcomes. The replay used 336 rule evaluations and zero new acquisitions.

| Rule | Mean immediate gain |
| --- | ---: |
| Composition-only | 0.011865 |
| Paired true-XRD oracle | 0.014338 |
| Independent-null true-XRD oracle | 0.013137 |

The paired oracle changed 10 of 112 next choices versus composition-only. The randomized oracle changed 16, and the two oracles differed on 15 states. The paired oracle's seed-equal mean gain advantage was 0.002473 over composition-only and 0.001202 over the randomized oracle. Seed 260406 accounted for the entire paired advantage over composition-only. The replay measures one-step choices on the recorded baseline histories. The prior calibration gates remain unchanged.

To reconstruct the replay input on the coordinator, run `python prepare_replay.py` from `benchmarks/latent-band/replay` with the parent calibration ledger and shared MLflow available. It verifies the archived response bytes and pinned source hashes before saving the local replay input. The approved replay runs on Locust using the parent NumPy and SciPy versions.

[Replay charter](../benchmarks/latent-band/replay/campaigns/p4-latent-band-matched-replay-v1.json) · [Experiment issue](https://github.com/jonmui28/P4/issues/3) · [MLflow summary](http://127.0.0.1:5002/#/experiments/5/runs/fcfaf54d42eb4bfeae23e4fe94f246c3)
