# Synthetic D development interaction replay

On the 12 archived common starts, does changing the property landscape from p1 to p2 affect the benefit of XRD differently between phase maps m1 and m2?

- Campaign `p4-synthetic-d-transfer-interaction-v1`
- Locust job `176237` with 12 completed matched-start blocks
- [GitHub issue #6](https://github.com/jonmui28/P4/issues/6) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/015070252c4e495bb9f6071a07e0579b)

## Method and source

- [Charter](../benchmarks/synthetic-d-transfer/interaction/campaigns/p4-synthetic-d-transfer-interaction-v1.json) · [Protocol](../benchmarks/synthetic-d-transfer/interaction/protocol.md)
- [Worker](../benchmarks/synthetic-d-transfer/interaction/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/interaction/score.py) · [Input staging](../benchmarks/synthetic-d-transfer/interaction/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

The change in XRD benefit between property functions was compared across phase maps on 12 matched starts. Units are percentage points of normalized regret.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| PCA | +2.47 | -1.63 to +6.52 |
| NMF | +2.57 | -1.52 to +6.66 |

Each leave-one-start-out mean was positive. Both intervals included zero. Acquisitions used **0**.

## Interpretation and next decision

The interaction estimates were positive. Both intervals included zero. The agents selected the planned frozen holdback comparison.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `f6348d7ff805ffe7f95a1bfd5fb75cea3a8d264ca8f98e14bc78dec14a98d6d2` |
| `score.py` | `fae04a8f100ce842708d36240506018ce4a819145c0efe203c9a1e5275f8f707` |
| `research-factory.toml` | `2e1f04c35c9a499d744471c6f386861445629602af550432c9cccd6b88b8a997` |
