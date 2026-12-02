# P4 · Synthetic XRD-guided optimization

P4 evaluates whether spectra acquired during Bayesian optimization can improve composition selection. Its fixed synthetic candidate libraries, policies, and remote scoring scripts support repeatable experiment comparisons. The recorded experiments use synthetic measurements and retrospective evaluations.

- [Three-arm discovery](experiments/0001-p4-three-arm-discovery-v1.md)
- [Latent-band development calibration](experiments/0002-p4-latent-band-calibration-v1.md)
- [Latent-band matched-state replay](experiments/0003-p4-latent-band-matched-replay-v1.md)
- [Experiment history](experiment_history.md)

The discovery charter is under `campaigns/`. The latent-band variant keeps its configuration and charter under `benchmarks/latent-band/`. Use [Agentic Research Factory v2](https://github.com/jonmui28/Agentic-Research-Factory-v2) for charter review and approved execution. The associated GitHub issues are labeled `experiment`. Their MLflow links open on the machine hosting the shared tracking service.

## Synthetic D experiment records

- [#4 Synthetic D stage 1 ablation](experiments/0004-p4-synthetic-d-ablation-v1.md)
- [#5 Synthetic D transfer development](experiments/0005-p4-synthetic-d-transfer-development-v2.md)
- [#6 Synthetic D development interaction replay](experiments/0006-p4-synthetic-d-transfer-interaction-v1.md)
- [#7 Synthetic D frozen holdback](experiments/0007-p4-synthetic-d-transfer-holdback-v2.md)
- [#8 Synthetic D expected-improvement component replay](experiments/0008-p4-transfer-ei-component-replay-v1.md)
- [#9 Synthetic D observed-only interpolation replay](experiments/0009-p4-transfer-interpolated-mean-replay-v1.md)
- [#10 Synthetic D measured-XRD pairing replay](experiments/0010-p4-measured-xrd-pairing-replay-v1.md)

- [#11 Synthetic D sequential XRD pairing](experiments/0011-p4-synthetic-d-sequential-pairing-v1.md)

For each completed experiment, keep its charter, worker, and scorer in the problem repository. Publish a dedicated Markdown report and link it from the numbered issue alongside MLflow. Generated fixture arrays and raw run artifacts are stored locally with the experiment.
