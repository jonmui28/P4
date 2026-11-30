# Synthetic D transfer development

Do the Stage 1 PCA and NMF policies lower normalized BO regret across the four qualified Synthetic D development libraries? Each of twelve factory steps runs a matched start across all four libraries.

- Campaign `p4-synthetic-d-transfer-development-v2`
- Locust job `176227` with 12 completed matched-start blocks
- [GitHub issue #5](https://github.com/jonmui28/P4/issues/5) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/a2e19ffbd0174a7f985db0023a921dc3)

## Method and source

- [Charter](../benchmarks/synthetic-d-transfer/development/campaigns/p4-synthetic-d-transfer-development-v2.json) · [Protocol](../benchmarks/synthetic-d-transfer/development/protocol.md)
- [Worker](../benchmarks/synthetic-d-transfer/development/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/development/score_transfer.py) · [Input staging](../benchmarks/synthetic-d-transfer/development/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

Mean normalized simple-regret gains over adaptive evaluations 11–60. Units are percentage points of the library property range.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| PCA over composition-only | +0.93 | +0.08 to +1.81 |
| NMF over composition-only | +1.10 | +0.18 to +2.07 |
| NMF over PCA | +0.16 | -0.02 to +0.35 |

The study scheduled 17,280 simulated slots and computed 11,520 evaluations after deterministic reuse. It used zero physical measurements.

| Library | PCA gain over composition | NMF gain over composition |
| --- | ---: | ---: |
| development-v2-a003-m1-p1 | +1.30 | +1.42 |
| development-v2-a003-m1-p2 | +1.97 | +2.33 |
| development-v2-a003-m2-p1 | +1.13 | +1.15 |
| development-v2-a003-m2-p2 | -0.66 | -0.52 |

## Interpretation and next decision

Both XRD policies improved three of four libraries. The agents selected a retrospective phase-map-by-property interaction test.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `2d6a2c10b04ce6442faa7001321213bbaf9db4f4f7661a63d1fdce80bb647af1` |
| `score_transfer.py` | `22537bdaf96ac18b8854137e239be1644cddf76297f3737594f085cee867fbd0` |
| `research-factory.toml` | `93ae6862eaa120af14113fd38632e913ffb2b74706d7d1f1d025a044377d0409` |
