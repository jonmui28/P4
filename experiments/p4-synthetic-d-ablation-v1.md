# Synthetic D stage 1 ablation

Does history-fitted NMF improve Bayesian optimization over two-component PCA on the fixed Synthetic D archive, after matching initial designs, model seeds, and the acquisition pipeline? Each of the 12 factory steps is one matched start block.

- Campaign `p4-synthetic-d-ablation-v1`
- Locust job `176193` with 12 completed matched-start blocks
- [GitHub issue #4](https://github.com/jonmui28/P4/issues/4) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/d099ec898e3f4089aa860a049487d03a)

## Method and source

- [Charter](../benchmarks/synthetic-d/campaigns/p4-synthetic-d-ablation-v1.json) · [Protocol](../benchmarks/synthetic-d/README.md)
- [Worker](../benchmarks/synthetic-d/measurement.py) · [Scorer](../benchmarks/synthetic-d/score.py) · [Input staging](../benchmarks/synthetic-d/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

Mean normalized simple-regret gains over adaptive evaluations 11–60. Units are percentage points of the library property range.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| PCA over composition-only | +5.33 | +2.37 to +8.41 |
| NMF over composition-only | +5.71 | +3.30 to +8.51 |
| NMF over PCA | +0.38 | -0.35 to +1.53 |

The study scheduled 4,320 simulated slots and computed 2,880 evaluations after deterministic reuse. It used zero physical measurements.

## Interpretation and next decision

PCA and NMF both lowered regret relative to composition-only. Their average difference was small and sensitive to starting design.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `b254608d9c8045e563631674cd68ee3550cb4b45758acc8110fe51d6400b2f94` |
| `score.py` | `bd33b295ed12e99685810b35effdb17025083f5b3b89222f4fc56559dd4546d4` |
| `research-factory.toml` | `0d00fa392c7d4493d07981246c0a0c724921b79bde58f2b56f3fedb7f6ba00db` |
