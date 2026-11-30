# Synthetic D measured-XRD pairing replay

Does correct pairing of the observed XRD profiles with compositions improve the next decision on matched histories?

- Campaign `p4-measured-xrd-pairing-replay-v1`
- Locust job `176498` with 12 completed matched-start blocks
- [GitHub issue #10](https://github.com/jonmui28/P4/issues/10) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/5b052a1ee55d4d5c939e55bc072a63de)

## Method and source

- [Charter](../benchmarks/synthetic-d-transfer/measured-pairing/campaigns/p4-measured-xrd-pairing-replay-v1.json) · [Protocol](../benchmarks/synthetic-d-transfer/measured-pairing/protocol.md)
- [Worker](../benchmarks/synthetic-d-transfer/measured-pairing/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/measured-pairing/score.py) · [Input staging](../benchmarks/synthetic-d-transfer/measured-pairing/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

Replayed 192 complete histories and 12,864 arm evaluations. Reproduced all intact and composition-only references before scoring the comparisons.

Gains are changes in realized improvement over the incumbent in synthetic property units. These replays used zero new acquisitions.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| development PCA intact over shuffled | +0.0282 | +0.0087 to +0.0485 |
| development NMF intact over shuffled | +0.0310 | +0.0093 to +0.0526 |
| holdback PCA intact over shuffled | +0.0305 | +0.0145 to +0.0476 |
| holdback NMF intact over shuffled | +0.0272 | +0.0090 to +0.0459 |

Both representations passed the reviewed pairing rule. Intact-versus-composition estimates were positive in both cohorts, with all four corresponding intervals spanning zero. The pairing effect concerns the combined feature predictor and property GP on the fixed histories.

## Interpretation and next decision

Intact XRD pairing outperformed shuffling for PCA and NMF in both diagnostic cohorts.

The factory recorded a stop after the three delegated experiments. The current results leave open how much of the pairing benefit arises in the composition-to-feature predictor and how much arises in the property GP.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `f8c355270e53df449f2246bf1638377efed5d52d94c5a358e719e669ff344350` |
| `score.py` | `4bdb81b66c7b0677d3a95cf7a1f04d74fec1b685df4ee8983ce03872448201e8` |
| `research-factory.toml` | `de216ad8bb2c0c30d572b9416b9587deb0119b94f8e865564bb180370073c059` |
