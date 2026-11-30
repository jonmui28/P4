# P4 · Synthetic XRD-guided optimization

P4 evaluates whether spectra acquired during Bayesian optimization can improve composition selection. Its fixed synthetic candidate libraries, policies, and remote scoring scripts support repeatable experiment comparisons. Both recorded experiments use synthetic measurements.

- [Three-arm discovery](experiments/p4-three-arm-discovery-v1.md)
- [Latent-band development calibration](experiments/p4-latent-band-calibration-v1.md)
- [Latent-band matched-state replay](experiments/p4-latent-band-matched-replay-v1.md)
- [Experiment history](experiment_history.md)

The discovery charter is under `campaigns/`. The latent-band variant keeps its configuration and charter under `benchmarks/latent-band/`. Use [Agentic Research Factory v2](https://github.com/jonmui28/Agentic-Research-Factory-v2) for charter review and approved execution. The associated GitHub issues are labeled `experiment`. Their MLflow links open on the machine hosting the shared tracking service.
