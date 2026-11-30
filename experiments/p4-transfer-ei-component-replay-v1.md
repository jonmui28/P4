# Synthetic D expected-improvement component replay

On frozen development histories, does the mean or uncertainty component of expected improvement explain the value of oracle XRD at query time?

- Campaign `p4-transfer-ei-component-replay-v1`
- Locust job `176485` with 12 completed matched-start blocks
- [GitHub issue #8](https://github.com/jonmui28/P4/issues/8) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/b426fb38c56f469998351d4fa9a46f13)

## Method and source

- [Charter](../benchmarks/synthetic-d-transfer/ei-components/campaigns/p4-transfer-ei-component-replay-v1.json) · [Protocol](../benchmarks/synthetic-d-transfer/ei-components/protocol.md)
- [Worker](../benchmarks/synthetic-d-transfer/ei-components/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/ei-components/score.py) · [Input staging](../benchmarks/synthetic-d-transfer/ei-components/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

Verified 576 of 576 histories with 2,304 decision evaluations. The primary checkpoints were 10 and 19 observations. The reviewed component priority was **mean**.

Gains are changes in realized improvement over the incumbent in synthetic property units. These replays used zero new acquisitions.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| PCA mean only | +0.0407 | +0.0173 to +0.0651 |
| PCA uncertainty only | -0.0286 | -0.0477 to -0.0086 |
| PCA both | +0.0381 | +0.0084 to +0.0688 |
| NMF mean only | +0.0452 | +0.0120 to +0.0764 |
| NMF uncertainty only | -0.0315 | -0.0546 to -0.0091 |
| NMF both | +0.0432 | +0.0018 to +0.0896 |

## Interpretation and next decision

Replacing only the GP mean helped on early development histories. The agents selected a deployable mean-coordinate interpolation test.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `30e1ea0cc0bc85ea082f60cbf49fac8f7f2df6d7ae168220cde00bd0b02261f5` |
| `score.py` | `9f24d76d047761120a887bbe6bbaa1fe5d146df9831b6cd677b296d8203c0139` |
| `research-factory.toml` | `d069bf607c5875d00abd4d9e1136de42be0255692ffcb9c143b4fdcda45609df` |
