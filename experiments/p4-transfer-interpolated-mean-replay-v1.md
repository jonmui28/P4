# Synthetic D observed-only interpolation replay

Does observed-only simplex interpolation of XRD features improve the next choice when it changes only the property GP mean?

- Campaign `p4-transfer-interpolated-mean-replay-v1`
- Locust job `176491` with 12 completed matched-start blocks
- [GitHub issue #9](https://github.com/jonmui28/P4/issues/9) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/f362bdac92e341e3a3f9c65cce10e352)

## Method and source

- [Charter](../benchmarks/synthetic-d-transfer/interpolated-mean/campaigns/p4-transfer-interpolated-mean-replay-v1.json) · [Protocol](../benchmarks/synthetic-d-transfer/interpolated-mean/protocol.md)
- [Worker](../benchmarks/synthetic-d-transfer/interpolated-mean/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/interpolated-mean/score.py) · [Input staging](../benchmarks/synthetic-d-transfer/interpolated-mean/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

Compared 192 matched histories in 1,536 decision evaluations. Interpolation coverage was high. Both representations missed the reviewed advancement rule.

Gains are changes in realized improvement over the incumbent in synthetic property units. These replays used zero new acquisitions.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| development PCA interpolation mean over ridge | +0.0132 | -0.0180 to +0.0443 |
| development NMF interpolation mean over ridge | +0.0087 | -0.0191 to +0.0365 |
| holdback PCA interpolation mean over ridge | -0.0133 | -0.0302 to +0.0024 |
| holdback NMF interpolation mean over ridge | -0.0072 | -0.0257 to +0.0096 |

## Interpretation and next decision

The interpolation policy missed both advancement criteria. The agents selected a whole-profile permutation control.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `fddf7262c19c6d00a4ce36cc6b10150431782db147ac1ef12073ec54f91a9c1d` |
| `score.py` | `0fad8216956f9b45a05b738940e968f1a7c6e94f80e8d17d00bb0a0bf55ddc56` |
| `research-factory.toml` | `ace70c2fc87d6aeff10f37b684cd89bcba2ed930eaeecd6919964b30b966bc77` |
