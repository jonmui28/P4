# Synthetic D frozen holdback

Do the unchanged Stage 1 PCA and NMF policies lower BO regret across the four frozen Synthetic D holdback libraries? Each factory step is one matched start in all four libraries.

- Campaign `p4-synthetic-d-transfer-holdback-v2`
- Locust job `176238` with 12 completed matched-start blocks
- [GitHub issue #7](https://github.com/jonmui28/P4/issues/7) · [MLflow campaign summary and artifacts](http://127.0.0.1:5002/#/experiments/5/runs/4b831c4be51c45a885f837a4064f74bc)

## Method and source

- [Charter](../benchmarks/synthetic-d-transfer/holdback/campaigns/p4-synthetic-d-transfer-holdback-v2.json) · [Protocol](../benchmarks/synthetic-d-transfer/holdback/protocol.md)
- [Worker](../benchmarks/synthetic-d-transfer/holdback/measurement.py) · [Scorer](../benchmarks/synthetic-d-transfer/holdback/score_holdback.py) · [Input staging](../benchmarks/synthetic-d-transfer/holdback/prepare.py)
- Stage 1 numerical reference [policy and comparison code](../benchmarks/synthetic-d/README.md)

The experiment bundle pins the source and staged locally reconstructed inputs. The original candidate archive, staged arrays, and per-start traces are maintained with the experiment artifacts.

## Results

Mean normalized simple-regret gains over adaptive evaluations 11–60. Units are percentage points of the library property range.

| Contrast | Mean gain | Paired 95% interval |
| --- | ---: | ---: |
| PCA over composition-only | +2.36 | +1.48 to +3.25 |
| NMF over composition-only | +2.20 | +1.19 to +3.18 |
| NMF over PCA | -0.15 | -0.53 to +0.15 |

The study scheduled 17,280 simulated slots and computed 11,520 evaluations after deterministic reuse. It used zero physical measurements.

| Library | PCA gain over composition | NMF gain over composition |
| --- | ---: | ---: |
| holdback-p3940219-y13981231 | +0.02 | +0.23 |
| holdback-p3940219-y16811089 | +1.81 | +1.37 |
| holdback-p6077381-y13981231 | +3.26 | +3.17 |
| holdback-p6077381-y16811089 | +4.35 | +4.05 |

Both policies jointly **passed** the rule requiring a mean benefit of at least two points and a positive point estimate in all four libraries. The pooled intervals include gains below two points.

## Interpretation and next decision

Both unchanged XRD policies passed the point-estimate confirmation rule on the held-out family.

## Pinned executable fingerprints

| File | SHA-256 |
| --- | --- |
| `measurement.py` | `ab3b474941567be861bf3c9d8d5de05a565ab3d89732da1a047a735e6af89324` |
| `score_holdback.py` | `cc5dc9cd2028be821c9b416edaa525cf5dd598c82dbe3d83aae73a9aabec24fa` |
| `research-factory.toml` | `c59571334243144562c2306e64c1f3918fd11b3f69b20191c07cb8b2c87a2ff4` |
