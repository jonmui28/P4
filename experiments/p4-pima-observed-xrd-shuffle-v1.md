# Restored PIMA observed-spectrum pairing

Does early property-ranking gain require pairing each observed XRD spectrum with its measured composition?

- [Experiment issue #19](https://github.com/jonmui28/P4/issues/19) · [MLflow results](http://127.0.0.1:5002/#/experiments/5/runs/eeb956af6c744ca7a24584c495d91f7f) · [Frozen source](https://github.com/jonmui28/P4/tree/de30d0173fe076277a006c950aaee30bd37a65f3/benchmarks/pima-observed-xrd-shuffle)
- Locust job `177109`
- Started `2026-12-01T06:46:12Z` (UTC)
- Last replay block finished `2026-12-01T06:56:34.690887+00:00` (UTC)
- [Timestamped code archive](0019-20261201T064612Z-p4-pima-observed-xrd-shuffle-v1-code.zip)

## Design

[Charter](../benchmarks/pima-observed-xrd-shuffle/campaigns/p4-pima-observed-xrd-shuffle-v1.json) · [Protocol](../benchmarks/pima-observed-xrd-shuffle/protocol.md) · [Worker](../benchmarks/pima-observed-xrd-shuffle/historical_worker.py) · [Scorer](../benchmarks/pima-observed-xrd-shuffle/score.py)

The factory selected a fixed-history shuffle control after issue 18. Three prespecified whole-spectrum derangements were used per prefix to fit the single-CPU study budget, for 576 fits across 192 prefixes. The design preserved measured composition-property pairs, training seeds, network, active spectral losses, and GP fitting. All candidate forecasts were sealed before scoring. The replay required zero new measurements.

## Results

Paired minus shuffled top-decile recall was +3.65 percentage points.

| Metric | Mean | 95% interval |
| --- | ---: | ---: |
| Paired PIMA recall (%) | 42.06 | 35.77 to 48.35 |
| Shuffled PIMA recall (%) | 38.41 | 32.44 to 44.37 |
| Masked PIMA recall (%) | 39.86 | 33.54 to 46.19 |
| Paired minus shuffled (pp) | 3.65 | 1.95 to 5.35 |
| Paired minus masked (pp) | 2.20 | 0.92 to 3.48 |
| Shuffled minus masked (pp) | -1.46 | -2.85 to -0.07 |

## Interpretation and next decision

- The diagnostic covered the same 192 archived prefixes at 10 and 20 observations across eight development libraries. The protocol held observed composition–property pairs, model seeds, fitting settings, and restart budgets fixed while reassigning whole spectra among observed compositions. Three shuffle draws per prefix produced 576 fits with zero new acquisitions or physical measurements.
- At 10 observations, correct pairing gained only 0.10 percentage points of true top-decile property recall over shuffling, and the three draw-specific contrasts ranged from −0.92 to +1.16 points. At 20 observations, paired recall was 47.79% versus 40.58% shuffled, a 7.20-point gain. All three draws favored correct pairing at that checkpoint, by 6.97 to 7.42 points.
- Averaged over both checkpoints with equal library weights, paired recall exceeded shuffled recall by 3.65 points (descriptive 95% library interval 1.95 to 5.35), with a positive mean in all eight libraries. Correct pairing exceeded masking by 2.20 points (0.92 to 3.48), while shuffling fell 1.46 points below masking (shuffled minus masked interval −2.85 to −0.07). Both differences contributed to the pairing contrast.
- The XRD attribution criteria passed, but the PCA competitiveness criterion failed. Paired PIMA exceeded PCA plus ridge by 0.43 recall points at 10 observations and trailed it by 6.18 at 20. The pooled difference was −2.88 points (−6.54 to +0.78), with only two of eight library means positive. The lower bound fell below the required −2 points.
- Across the two checkpoints, mean top-decile recall and empirical coverage of nominal 90% prediction intervals were, respectively, 42.06% and 88.03% for paired PIMA, 38.41% and 88.10% for shuffled PIMA, 39.86% and 89.37% for masked PIMA, 40.65% and 92.38% for composition-only, and 44.94% and 88.00% for PCA plus ridge.
- The separate fixed-history replay also favored greedy selection over expected improvement for paired PIMA. Expected improvement scored 13.12 points lower on the next-choice comparison across five checkpoints. Under expected improvement, paired PIMA trailed PCA by 24.22 points.

At 20 observations, correct XRD pairing improved PIMA’s top-decile recall by 7.20 percentage points over shuffling, yet PIMA recovered only 47.79% of true top-decile candidates versus 53.97% for PCA plus ridge. Property RMSE was close (0.131 versus 0.128), while the XRD reconstruction gap was larger (normalized RMSE 0.389 versus 0.315). The most informative next test is to identify which candidates account for the 6.18-point recall deficit and whether those same candidates have unusually poor PIMA spectral forecasts.

Compare the sealed, correctly paired restored-PIMA and PCA-plus-ridge forecasts on all 96 archived 20-observation prefixes across the eight development libraries. Match both arms by prefix and held-out candidate ID, apply the original ranking and tie rules, and verify that the matched records reproduce the 6.18-point gap. Use held-out properties and spectra only for scoring. For each candidate, compute PIMA minus PCA XRD reconstruction error on the same normalized scale. Before examining property hits, divide each prefix into thirds by this error difference and record the bin boundaries so the sign is interpretable. In each third, count true top-decile candidates recovered only by PCA and only by PIMA. Report the difference in counts both per true top-decile candidate in that third and per true top-decile candidate in the whole prefix. The first metric measures how the miss rate varies with spectral error. The second gives contributions that sum to the recall gap. For candidates recovered by only one arm, report how many percentile ranks the other arm missed its cutoff by. Average paired results within each library, then weight libraries equally and report a descriptive 95% interval across the eight library means. This requires archived candidate-level forecasts and scoring targets, zero refits, and zero acquisitions.

Intervals describe these eight opened Synthetic D libraries under the fixed shuffle draws. The previous sequential gate was missed.
